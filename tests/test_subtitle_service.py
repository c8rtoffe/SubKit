"""Unit and real-MKV integration tests for SubtitleService."""

from pathlib import Path
import pytest

from config import AppConfig
from services.subtitle_service import SubtitleService
from utils.errors import (
    CorruptedMkvError,
    EmptySubtitlesError,
    NoSubtitleTracksError,
    TrackNotFoundError,
    UnsupportedCodecError,
    ValidationError,
)


def _make_dummy_mkv(tmp_path: Path, name: str = "Movie.mkv") -> Path:
    """Create a dummy file with valid EBML magic bytes for mocked service tests."""
    path = tmp_path / name
    path.write_bytes(b"\x1a\x45\xdf\xa3" + b"\x00" * 32)
    return path


def test_real_mkv_scan_and_extract_end_to_end(
    sample_mkv_path: Path, app_config: AppConfig
) -> None:
    """Verify real py_subtitle_extractor scanning and UTF-8 Sinhala SRT extraction."""
    service = SubtitleService(app_config)
    mkv_path, tracks = service.scan_tracks(str(sample_mkv_path))

    assert mkv_path == sample_mkv_path
    assert len(tracks) == 1
    assert tracks[0].track_number == 1
    assert tracks[0].codec_id == "S_TEXT/UTF8"
    assert tracks[0].language == "si"
    assert tracks[0].name == "Sinhala"
    assert tracks[0].supported is True

    result = service.extract_track_as_srt(str(sample_mkv_path), 1)
    assert result.filename == "Sample Movie.si.srt"
    assert result.entry_count == 1
    assert "00:00:01,000 --> 00:00:03,500" in result.srt_content
    assert "ආයුබෝවන්\nසාදරයෙන් පිළිගනිමු" in result.srt_content


def test_scan_tracks_handles_missing_language_and_name_and_unsupported_codecs(
    tmp_path: Path, app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Tracks with missing language/name get friendly labels; PGS/VobSub are marked unsupported."""
    mkv = _make_dummy_mkv(tmp_path)
    monkeypatch.setattr(
        "services.subtitle_service.extract_subtitle_tracks",
        lambda _path: [
            {"type": 0x11, "track_number": 3, "codec_id": "S_TEXT/UTF8", "language": "", "name": None},
            {"type": 0x11, "track_number": 4, "codec_id": "S_HDMV/PGS", "language": "en", "name": "Blu-ray"},
            {"type": 0x11, "track_number": 5, "codec_id": "S_VOBSUB", "language": "ja", "name": "DVD"},
            {"type": 0x11, "track_number": 6, "codec_id": "S_CUSTOM/BIN", "language": "fr", "name": ""},
        ],
    )

    service = SubtitleService(app_config)
    _, tracks = service.scan_tracks(str(mkv))

    assert tracks[0].language_display == "Not specified"
    assert tracks[0].name_display == "Untitled track"
    assert tracks[0].supported is True

    assert tracks[1].supported is False
    assert "PGS" in tracks[1].unsupported_reason

    assert tracks[2].supported is False
    assert "VobSub" in tracks[2].unsupported_reason

    assert tracks[3].supported is False
    assert "S_CUSTOM/BIN" in tracks[3].unsupported_reason


def test_scan_tracks_rejects_corrupted_header_and_parser_errors(
    tmp_path: Path, app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Invalid EBML header or parser EOFError/IndexError raises CorruptedMkvError."""
    bad_file = tmp_path / "bad.mkv"
    bad_file.write_bytes(b"NOT_EBML")
    service = SubtitleService(app_config)

    with pytest.raises(CorruptedMkvError):
        service.scan_tracks(str(bad_file))

    mkv = _make_dummy_mkv(tmp_path)
    monkeypatch.setattr(
        "services.subtitle_service.extract_subtitle_tracks",
        lambda _path: (_ for _ in ()).throw(EOFError("truncated")),
    )
    with pytest.raises(CorruptedMkvError):
        service.scan_tracks(str(mkv))


def test_scan_tracks_no_subtitles_raises(
    tmp_path: Path, app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Empty track list raises NoSubtitleTracksError."""
    mkv = _make_dummy_mkv(tmp_path)
    monkeypatch.setattr("services.subtitle_service.extract_subtitle_tracks", lambda _path: [])

    service = SubtitleService(app_config)
    with pytest.raises(NoSubtitleTracksError):
        service.scan_tracks(str(mkv))


def test_extract_rejects_invalid_track_number_missing_track_and_unsupported_codec(
    tmp_path: Path, app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Invalid track type, missing track number, and PGS codec raise distinct errors."""
    mkv = _make_dummy_mkv(tmp_path)
    monkeypatch.setattr(
        "services.subtitle_service.extract_subtitle_tracks",
        lambda _path: [
            {"type": 0x11, "track_number": 2, "codec_id": "S_HDMV/PGS", "language": "en", "name": ""},
        ],
    )
    service = SubtitleService(app_config)

    with pytest.raises(ValidationError):
        service.extract_track_as_srt(str(mkv), True)
    with pytest.raises(ValidationError):
        service.extract_track_as_srt(str(mkv), 0)
    with pytest.raises(TrackNotFoundError):
        service.extract_track_as_srt(str(mkv), 99)
    with pytest.raises(UnsupportedCodecError, match="PGS"):
        service.extract_track_as_srt(str(mkv), 2)


def test_extract_cleans_ass_handles_multiline_overlapping_and_duplicate_languages(
    tmp_path: Path, app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify ASS cleaning, empty cue filtering, overlapping timings, negative timestamps, and duplicate languages."""
    mkv = _make_dummy_mkv(tmp_path, "Anime Film.mkv")
    monkeypatch.setattr(
        "services.subtitle_service.extract_subtitle_tracks",
        lambda _path: [
            {"type": 0x11, "track_number": 2, "codec_id": "S_TEXT/ASS", "language": "en", "name": "Signs"},
            {"type": 0x11, "track_number": 3, "codec_id": "S_TEXT/UTF8", "language": "en", "name": "Full"},
        ],
    )
    monkeypatch.setattr(
        "services.subtitle_service.extract_subtitles",
        lambda _path, _track: [
            (-200, "1,0,Default,,0,0,0,,{\\i1}First\\N{\\b1}Line{\\b0}", 2500),
            (1000, "2,,Default,,0,0,0,,Overlapping\\hcue", 4000),
            (1500, "3,0,Default,,0,0,0,,{\\pos(100,200)}"),
            (5000, "4,0,Default,,0,0,0,,   "),
            (7000, "5,0,Default,,0,0,0,,Final line"),
        ],
    )

    service = SubtitleService(app_config)
    result = service.extract_track_as_srt(str(mkv), 2)

    assert result.filename == "Anime Film.en.track2.srt"
    assert result.entry_count == 3
    assert "1\n00:00:00,000 --> 00:00:02,500\nFirst\nLine\n\n" in result.srt_content
    assert "2\n00:00:01,000 --> 00:00:04,000\nOverlapping cue\n\n" in result.srt_content
    assert "3\n00:00:07,000 --> 00:00:10,000\nFinal line\n\n" in result.srt_content


def test_extract_zero_usable_entries_raises_empty_subtitles_error(
    tmp_path: Path, app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When extraction returns zero or only blank entries, raise EmptySubtitlesError."""
    mkv = _make_dummy_mkv(tmp_path)
    monkeypatch.setattr(
        "services.subtitle_service.extract_subtitle_tracks",
        lambda _path: [
            {"type": 0x11, "track_number": 1, "codec_id": "S_TEXT/UTF8", "language": "en", "name": ""},
        ],
    )
    monkeypatch.setattr(
        "services.subtitle_service.extract_subtitles",
        lambda _path, _track: [(1000, "   \n  "), (2000, "")],
    )

    service = SubtitleService(app_config)
    with pytest.raises(EmptySubtitlesError):
        service.extract_track_as_srt(str(mkv), 1)


def test_extract_strips_ass_vector_drawing_commands(
    tmp_path: Path, app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ASS vector drawing spans ({\\p1}...{\\p0}) are removed instead of leaking coordinates."""
    mkv = _make_dummy_mkv(tmp_path)
    monkeypatch.setattr(
        "services.subtitle_service.extract_subtitle_tracks",
        lambda _path: [
            {"type": 0x11, "track_number": 1, "codec_id": "S_TEXT/ASS", "language": "en", "name": "Signs"},
        ],
    )
    monkeypatch.setattr(
        "services.subtitle_service.extract_subtitles",
        lambda _path, _track: [
            (1000, "1,0,Default,,0,0,0,,{\\p1}m 0 0 l 100 0 100 100{\\p0}", 2500),
            (3000, "2,0,Default,,0,0,0,,Spoken line", 5000),
        ],
    )

    service = SubtitleService(app_config)
    result = service.extract_track_as_srt(str(mkv), 1)

    assert result.entry_count == 1
    assert "m 0 0" not in result.srt_content
    assert "Spoken line" in result.srt_content
