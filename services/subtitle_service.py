"""Service layer wrapping py_subtitle_extractor for scanning and extracting MKV subtitles."""

from dataclasses import asdict, dataclass
import logging
from pathlib import Path
import re
from typing import Any, Optional, Sequence, Tuple, Union

from py_subtitle_extractor import extract_subtitle_tracks, extract_subtitles
from py_subtitle_extractor.srt import format_timestamp

from config import AppConfig
from utils.errors import (
    CorruptedMkvError,
    EmptySubtitlesError,
    FileAccessError,
    FileNotFoundAppError,
    NoSubtitleTracksError,
    SubtitleAppError,
    TrackNotFoundError,
    UnsupportedCodecError,
    ValidationError,
)
from utils.filename_sanitizer import build_srt_filename, sanitize_language_code
from utils.path_validator import (
    WINDOWS_LOCK_ERRORS,
    WINDOWS_MISSING_ERRORS,
    to_os_open_path,
    validate_mkv_path,
)

logger = logging.getLogger(__name__)

EBML_MAGIC: bytes = b"\x1a\x45\xdf\xa3"
ASS_DRAWING_SPAN_RE = re.compile(
    r"\{[^{}]*\\p[1-9][0-9]*[^{}]*\}.*?(?:\{[^{}]*\\p0[^{}]*\}|$)",
    re.DOTALL,
)
ASS_OVERRIDE_TAG_RE = re.compile(r"\{[^{}]*\}")
ASS_NEWLINE_RE = re.compile(r"\\[Nn]")
ASS_HARD_SPACE_RE = re.compile(r"\\h")
ASS_FIELD_PREFIX_COMMAS: int = 8

PLAIN_TEXT_CODECS: dict[str, str] = {
    "S_TEXT/UTF8": "SubRip (SRT / UTF-8)",
    "S_TEXT/ASCII": "SubRip (SRT / ASCII)",
    "S_TEXT/WEBVTT": "WebVTT (text)",
}

ASS_TEXT_CODECS: dict[str, str] = {
    "S_TEXT/ASS": "Advanced SubStation Alpha (ASS)",
    "S_TEXT/SSA": "SubStation Alpha (SSA)",
    "S_ASS": "Advanced SubStation Alpha (ASS)",
    "S_SSA": "SubStation Alpha (SSA)",
}

UNSUPPORTED_CODEC_INFO: dict[str, tuple[str, str]] = {
    "S_HDMV/PGS": (
        "Blu-ray PGS (image-based)",
        "Image-based Blu-ray PGS subtitles cannot be extracted as text .srt by this tool.",
    ),
    "S_VOBSUB": (
        "DVD VobSub (image-based)",
        "Image-based DVD VobSub subtitles cannot be extracted as text .srt by this tool.",
    ),
    "S_DVBSUB": (
        "DVB Subtitles (image-based)",
        "Image-based DVB subtitles cannot be extracted as text .srt by this tool.",
    ),
    "S_IMAGE/BMP": (
        "Bitmap image subtitles",
        "Image-based bitmap subtitles cannot be extracted as text .srt by this tool.",
    ),
    "S_HDMV/TEXTST": (
        "HDMV TextST",
        "HDMV TextST subtitles are not supported by this tool.",
    ),
    "S_KATE": (
        "Ogg Kate",
        "Ogg Kate subtitles are not supported by this tool.",
    ),
    "S_TEXT/USF": (
        "Universal Subtitle Format (XML)",
        "USF XML subtitles are not supported by this tool.",
    ),
}

RawSubtitleEntry = Union[Tuple[int, str], Tuple[int, str, int]]


@dataclass(frozen=True)
class SubtitleTrack:
    """Normalized metadata for a single MKV subtitle track."""

    track_number: int
    codec_id: str
    codec_label: str
    language: str
    language_display: str
    name: str
    name_display: str
    supported: bool
    unsupported_reason: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize track metadata to a JSON-compatible dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class ExtractedSubtitle:
    """Result of extracting and formatting one subtitle track into UTF-8 SRT."""

    filename: str
    srt_content: str
    entry_count: int
    track: SubtitleTrack


def classify_codec(codec_id: str) -> tuple[bool, str, str]:
    """Return (is_supported, codec_label, unsupported_reason) for a Matroska CodecID."""
    normalized = codec_id.strip().upper()
    if normalized in PLAIN_TEXT_CODECS:
        return True, PLAIN_TEXT_CODECS[normalized], ""
    if normalized in ASS_TEXT_CODECS:
        return True, ASS_TEXT_CODECS[normalized], ""
    if normalized in UNSUPPORTED_CODEC_INFO:
        label, reason = UNSUPPORTED_CODEC_INFO[normalized]
        return False, label, reason
    label = codec_id.strip() or "Unknown codec"
    reason = (
        f"Subtitle codec '{label}' is not supported. "
        "Only text-based tracks (SRT, ASS/SSA, WebVTT) can be extracted."
    )
    return False, label, reason


def _is_ass_codec(codec_id: str) -> bool:
    """Return True if the Matroska CodecID is an ASS/SSA text subtitle format."""
    return codec_id.strip().upper() in ASS_TEXT_CODECS


def _clean_ass_dialogue(raw_text: str) -> str:
    """Strip Matroska ASS/SSA block fields and inline override tags into plain text."""
    text = raw_text
    parts = text.split(",", ASS_FIELD_PREFIX_COMMAS)
    if (
        len(parts) == ASS_FIELD_PREFIX_COMMAS + 1
        and parts[0].strip().lstrip("-").isdigit()
        and (parts[1].strip() == "" or parts[1].strip().lstrip("-").isdigit())
    ):
        text = parts[ASS_FIELD_PREFIX_COMMAS]

    text = ASS_DRAWING_SPAN_RE.sub("", text)
    text = ASS_NEWLINE_RE.sub("\n", text)
    text = ASS_HARD_SPACE_RE.sub(" ", text)
    text = ASS_OVERRIDE_TAG_RE.sub("", text)
    return text


def _normalize_cue_text(raw_text: str, is_ass: bool) -> str:
    """Normalize line endings and drop blank lines that would split an SRT cue."""
    cleaned = _clean_ass_dialogue(raw_text) if is_ass else raw_text
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in cleaned.split("\n") if line.strip()]
    return "\n".join(lines)


def _format_entries_to_srt(
    entries: Sequence[RawSubtitleEntry],
    is_ass: bool,
    default_duration_ms: int,
) -> tuple[str, int]:
    """Convert raw library entries into valid UTF-8 SRT text and cue count."""
    normalized_cues: list[tuple[int, int, str, Optional[int]]] = []

    for index, entry in enumerate(entries):
        if len(entry) == 2:
            raw_start, raw_text = entry
            raw_end: Optional[int] = None
        elif len(entry) >= 3:
            raw_start, raw_text, raw_end = entry[0], entry[1], entry[2]
        else:
            continue

        if not isinstance(raw_text, str):
            continue

        cue_text = _normalize_cue_text(raw_text, is_ass=is_ass)
        if not cue_text:
            continue

        start_ms = max(0, int(raw_start))
        explicit_end_ms: Optional[int] = None
        if raw_end is not None:
            parsed_end = int(raw_end)
            if parsed_end > start_ms:
                explicit_end_ms = parsed_end

        normalized_cues.append((index, start_ms, cue_text, explicit_end_ms))

    if not normalized_cues:
        return "", 0

    normalized_cues.sort(key=lambda item: (item[1], item[0]))

    blocks: list[str] = []
    cue_total = len(normalized_cues)
    for pos, (_, start_ms, cue_text, explicit_end_ms) in enumerate(normalized_cues):
        if explicit_end_ms is not None:
            end_ms = explicit_end_ms
        else:
            next_start = (
                normalized_cues[pos + 1][1] if pos + 1 < cue_total else None
            )
            if next_start is not None and next_start > start_ms:
                end_ms = min(next_start, start_ms + default_duration_ms)
            else:
                end_ms = start_ms + default_duration_ms

        start_ts = format_timestamp(start_ms)
        end_ts = format_timestamp(end_ms)
        blocks.append(f"{pos + 1}\n{start_ts} --> {end_ts}\n{cue_text}\n\n")

    return "".join(blocks), cue_total


def _normalize_track(raw_track: dict[str, Any]) -> SubtitleTrack:
    """Convert a raw dictionary returned by py_subtitle_extractor into SubtitleTrack."""
    raw_num = raw_track.get("track_number")
    track_number = int(raw_num) if isinstance(raw_num, int) and not isinstance(raw_num, bool) else 0
    codec_id = str(raw_track.get("codec_id") or "").strip()
    language = str(raw_track.get("language") or "").strip()
    name = str(raw_track.get("name") or "").strip()

    supported, codec_label, unsupported_reason = classify_codec(codec_id)
    return SubtitleTrack(
        track_number=track_number,
        codec_id=codec_id or "Unknown",
        codec_label=codec_label,
        language=language,
        language_display=language if language else "Not specified",
        name=name,
        name_display=name if name else "Untitled track",
        supported=supported,
        unsupported_reason=unsupported_reason,
    )


def _verify_ebml_header(open_path: str) -> None:
    """Confirm the file begins with the EBML header magic bytes before parsing."""
    try:
        with open(open_path, "rb") as handle:
            magic = handle.read(len(EBML_MAGIC))
    except FileNotFoundError as exc:
        raise FileNotFoundAppError(
            "The specified .mkv file could not be found."
        ) from exc
    except PermissionError as exc:
        raise FileAccessError(
            "Cannot read this file because permission was denied or it is locked by another program."
        ) from exc
    except OSError as exc:
        winerror = getattr(exc, "winerror", None)
        if winerror in WINDOWS_LOCK_ERRORS:
            raise FileAccessError(
                "Cannot read this file because it is in use or locked by another program."
            ) from exc
        if winerror in WINDOWS_MISSING_ERRORS:
            raise FileNotFoundAppError(
                "The specified .mkv file could not be found."
            ) from exc
        raise CorruptedMkvError(
            "Failed while reading the .mkv file header."
        ) from exc

    if magic != EBML_MAGIC:
        raise CorruptedMkvError(
            "This file is not a valid or readable MKV container (missing EBML header)."
        )


def _map_extractor_exception(exc: Exception, action: str) -> SubtitleAppError:
    """Translate low-level parser/IO exceptions into clear user-facing errors."""
    if isinstance(exc, FileNotFoundError):
        return FileNotFoundAppError("The specified .mkv file could not be found.")
    if isinstance(exc, PermissionError):
        return FileAccessError(
            "Cannot read this file because permission was denied or it is locked by another program."
        )
    if isinstance(exc, OSError):
        winerror = getattr(exc, "winerror", None)
        if winerror in WINDOWS_LOCK_ERRORS:
            return FileAccessError(
                "Cannot read this file because it is in use or locked by another program."
            )
        if winerror in WINDOWS_MISSING_ERRORS:
            return FileNotFoundAppError("The specified .mkv file could not be found.")
        return CorruptedMkvError(
            f"Could not {action} the MKV file because the file could not be read properly."
        )
    if isinstance(exc, (EOFError, IndexError, ValueError, OverflowError, TypeError, MemoryError)):
        return CorruptedMkvError(
            f"Could not {action} the MKV file because it appears corrupted or truncated."
        )
    return CorruptedMkvError(
        f"Could not {action} the MKV file due to an unexpected file structure."
    )


class SubtitleService:
    """Application service for inspecting MKV subtitle tracks and exporting SRT."""

    def __init__(self, config: AppConfig) -> None:
        self._config = config

    def scan_tracks(self, raw_path: Optional[str]) -> tuple[Path, list[SubtitleTrack]]:
        """Validate the MKV path and return normalized subtitle track metadata."""
        mkv_path = validate_mkv_path(
            raw_path,
            allowed_extensions=self._config.allowed_extensions,
        )
        open_path = to_os_open_path(mkv_path)
        _verify_ebml_header(open_path)

        try:
            raw_tracks = extract_subtitle_tracks(open_path)
        except SubtitleAppError:
            raise
        except Exception as exc:
            logger.warning("Track scan failed for %s: %s", mkv_path.name, exc)
            raise _map_extractor_exception(exc, action="scan") from exc

        if not raw_tracks:
            raise NoSubtitleTracksError(
                "No subtitle tracks were found in this .mkv file."
            )

        tracks = [_normalize_track(raw_track) for raw_track in raw_tracks]
        return mkv_path, tracks

    def extract_track_as_srt(
        self,
        raw_path: Optional[str],
        track_number: Any,
    ) -> ExtractedSubtitle:
        """Extract the chosen subtitle track from an MKV file and format it as UTF-8 SRT."""
        if (
            isinstance(track_number, bool)
            or not isinstance(track_number, int)
            or track_number <= 0
        ):
            raise ValidationError("Please select a valid subtitle track number.")

        mkv_path, tracks = self.scan_tracks(raw_path)
        selected_track = next(
            (track for track in tracks if track.track_number == track_number),
            None,
        )
        if selected_track is None:
            raise TrackNotFoundError(
                f"Subtitle track #{track_number} was not found in this .mkv file."
            )

        if not selected_track.supported:
            raise UnsupportedCodecError(selected_track.unsupported_reason)

        open_path = to_os_open_path(mkv_path)
        try:
            raw_entries = extract_subtitles(open_path, track_number)
        except SubtitleAppError:
            raise
        except Exception as exc:
            logger.warning(
                "Subtitle extraction failed for %s track #%d: %s",
                mkv_path.name,
                track_number,
                exc,
            )
            raise _map_extractor_exception(exc, action="extract subtitles from") from exc

        srt_content, entry_count = _format_entries_to_srt(
            raw_entries,
            is_ass=_is_ass_codec(selected_track.codec_id),
            default_duration_ms=self._config.default_subtitle_duration_ms,
        )
        if entry_count == 0 or not srt_content:
            raise EmptySubtitlesError(
                "Extraction finished with zero subtitle entries, so no empty .srt file was downloaded."
            )

        selected_lang_key = sanitize_language_code(selected_track.language)
        same_language_count = sum(
            1
            for track in tracks
            if sanitize_language_code(track.language) == selected_lang_key
        )
        filename = build_srt_filename(
            mkv_path=mkv_path,
            language=selected_track.language,
            track_number=selected_track.track_number,
            include_track_number=same_language_count > 1,
            max_stem_length=self._config.max_filename_stem_length,
        )

        return ExtractedSubtitle(
            filename=filename,
            srt_content=srt_content,
            entry_count=entry_count,
            track=selected_track,
        )
