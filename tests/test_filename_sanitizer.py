"""Unit tests for Windows filename and HTTP header sanitization."""

from pathlib import Path

from utils.filename_sanitizer import (
    build_content_disposition,
    build_srt_filename,
    sanitize_filename_component,
    sanitize_language_code,
)


def test_build_srt_filename_standard_and_unicode() -> None:
    """Filename combines sanitized MKV stem and language code."""
    assert build_srt_filename(Path("D:/Movies/MovieName.mkv"), "en", 3) == "MovieName.en.srt"
    assert (
        build_srt_filename(Path("D:/Movies/සිංහල චිත්‍රපටය.mkv"), "si", 2)
        == "සිංහල චිත්‍රපටය.si.srt"
    )
    assert (
        build_srt_filename(Path("D:/Movies/日本語タイトル.mkv"), "ja", 4)
        == "日本語タイトル.ja.srt"
    )


def test_build_srt_filename_handles_duplicate_language_tracks() -> None:
    """When multiple tracks share a language, include track number to avoid collisions."""
    filename = build_srt_filename(
        Path("Movie.mkv"),
        "en",
        track_number=5,
        include_track_number=True,
    )
    assert filename == "Movie.en.track5.srt"


def test_sanitize_filename_replaces_illegal_windows_chars_and_reserved_names() -> None:
    """Illegal Windows chars and reserved device names are safely neutralized."""
    assert sanitize_filename_component('Bad<>:"/\\|?*Name.. ') == "Bad_________Name"
    assert sanitize_filename_component("CON") == "_CON"
    assert sanitize_filename_component("nul.txt") == "_nul.txt"
    assert sanitize_filename_component("com1") == "_com1"
    assert sanitize_filename_component("...") == "subtitles"


def test_sanitize_filename_truncates_very_long_stems() -> None:
    """Extremely long stems are truncated cleanly to max_length."""
    long_stem = "x" * 300
    sanitized = sanitize_filename_component(long_stem, max_length=100)
    assert len(sanitized) == 100


def test_sanitize_language_code_fallbacks_and_cleaning() -> None:
    """Missing or invalid language tags safely default to 'und'."""
    assert sanitize_language_code(None) == "und"
    assert sanitize_language_code("") == "und"
    assert sanitize_language_code("EN-US") == "en-us"
    assert sanitize_language_code("../evil;lang") == "evillang"
    assert sanitize_language_code("$$$") == "und"


def test_build_content_disposition_prevents_header_injection_and_supports_utf8() -> None:
    """Control characters are stripped and RFC 5987 UTF-8 filename* is emitted."""
    header = build_content_disposition('Movie\r\nX-Injected: yes; "test".si.srt')
    assert "\r" not in header
    assert "\n" not in header
    assert 'filename="' in header
    assert "filename*=UTF-8''" in header

    unicode_header = build_content_disposition("සිංහල.si.srt")
    assert "filename*=UTF-8''" in unicode_header
    assert "%E0%B7%83" in unicode_header
