"""Filename and HTTP Content-Disposition sanitization for Windows downloads."""

from pathlib import Path
import re
from typing import Optional
import unicodedata
from urllib.parse import quote

INVALID_WINDOWS_CHARS_RE = re.compile(r'[<>:"/\\|?*]')
WHITESPACE_RE = re.compile(r"\s+")
LANGUAGE_ALLOWED_RE = re.compile(r"[^A-Za-z0-9_-]")
MAX_LANGUAGE_LENGTH: int = 16
DEFAULT_LANGUAGE_CODE: str = "und"
DEFAULT_STEM_FALLBACK: str = "subtitles"
WINDOWS_RESERVED_NAMES: frozenset[str] = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


def sanitize_filename_component(
    value: str,
    fallback: str = DEFAULT_STEM_FALLBACK,
    max_length: int = 180,
) -> str:
    """Sanitize a filename stem for Windows while preserving valid Unicode text."""
    normalized = unicodedata.normalize("NFC", value)
    without_controls = "".join(
        ch for ch in normalized if ord(ch) >= 32 and ord(ch) != 127
    )
    replaced = INVALID_WINDOWS_CHARS_RE.sub("_", without_controls)
    collapsed = WHITESPACE_RE.sub(" ", replaced).strip(" .")

    if len(collapsed) > max_length:
        collapsed = collapsed[:max_length].strip(" .")

    if not collapsed:
        return fallback

    base_name = collapsed.split(".", 1)[0].upper()
    if base_name in WINDOWS_RESERVED_NAMES:
        prefixed = f"_{collapsed}"
        return prefixed[:max_length]

    return collapsed


def sanitize_language_code(language: Optional[str]) -> str:
    """Sanitize a subtitle language tag into a safe lowercase filename segment."""
    if not isinstance(language, str):
        return DEFAULT_LANGUAGE_CODE

    cleaned = LANGUAGE_ALLOWED_RE.sub("", language.strip()).lower()
    cleaned = cleaned.strip("_-")[:MAX_LANGUAGE_LENGTH]
    return cleaned or DEFAULT_LANGUAGE_CODE


def build_srt_filename(
    mkv_path: Path,
    language: Optional[str],
    track_number: int,
    include_track_number: bool = False,
    max_stem_length: int = 180,
) -> str:
    """Build a Windows-safe .srt download filename from the MKV name and language."""
    stem = sanitize_filename_component(
        mkv_path.stem,
        fallback=DEFAULT_STEM_FALLBACK,
        max_length=max_stem_length,
    )
    lang = sanitize_language_code(language)
    if include_track_number:
        return f"{stem}.{lang}.track{track_number}.srt"
    return f"{stem}.{lang}.srt"


def build_content_disposition(filename: str) -> str:
    """Build a header-injection-safe Content-Disposition with UTF-8 filename*."""
    safe_name = "".join(
        ch for ch in filename if ord(ch) >= 32 and ord(ch) != 127
    ).strip()
    if not safe_name:
        safe_name = f"{DEFAULT_STEM_FALLBACK}.srt"

    ascii_chars = []
    for ch in safe_name:
        if 32 <= ord(ch) <= 126 and ch not in {'"', "\\", ";"}:
            ascii_chars.append(ch)
        else:
            ascii_chars.append("_")
    ascii_fallback = "".join(ascii_chars).strip(" .") or f"{DEFAULT_STEM_FALLBACK}.srt"

    encoded_utf8 = quote(safe_name, safe="")
    return f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{encoded_utf8}'
