"""Unit tests for Windows path normalization and MKV file validation."""

import os
from pathlib import Path
import pytest

from utils.errors import FileAccessError, FileNotFoundAppError, ValidationError
from utils.path_validator import (
    normalize_user_path,
    to_os_open_path,
    validate_mkv_path,
)


def test_normalize_strips_whitespace_and_quotes() -> None:
    """Surrounding whitespace and outer matching quotes should be stripped."""
    assert normalize_user_path('  "C:\\Movies\\My Movie.mkv"  ') == "C:\\Movies\\My Movie.mkv"
    assert normalize_user_path("  'D:\\Movies\\Test.mkv' ") == "D:\\Movies\\Test.mkv"


@pytest.mark.parametrize("raw", [None, "", "   ", '""', "''"])
def test_normalize_rejects_empty_values(raw: object) -> None:
    """Empty, whitespace-only, or quote-only paths must raise ValidationError."""
    with pytest.raises(ValidationError):
        normalize_user_path(raw)  # type: ignore[arg-type]


def test_normalize_rejects_control_characters() -> None:
    """Paths containing null bytes or ASCII control chars must be rejected."""
    with pytest.raises(ValidationError):
        normalize_user_path("C:\\Movies\\bad\x00file.mkv")
    with pytest.raises(ValidationError):
        normalize_user_path("C:\\Movies\\bad\nfile.mkv")


def test_validate_mkv_path_accepts_spaces_quotes_and_unicode(tmp_path: Path) -> None:
    """Valid .mkv files with spaces, quotes, Sinhala, and Japanese characters pass."""
    unicode_dir = tmp_path / "සිංහල ෆෝල්ඩරය 日本語"
    unicode_dir.mkdir(parents=True)
    mkv_file = unicode_dir / "මගේ චිත්‍රපටය 映画.MKV"
    mkv_file.write_bytes(b"\x1a\x45\xdf\xa3demo")

    validated = validate_mkv_path(f'  "{mkv_file}"  ')
    assert validated == mkv_file


def test_validate_mkv_path_rejects_missing_file(tmp_path: Path) -> None:
    """Non-existent paths raise FileNotFoundAppError."""
    missing = tmp_path / "missing.mkv"
    with pytest.raises(FileNotFoundAppError):
        validate_mkv_path(str(missing))


def test_validate_mkv_path_rejects_directory(tmp_path: Path) -> None:
    """Directory paths raise ValidationError instead of attempting to read."""
    folder = tmp_path / "movie.mkv"
    folder.mkdir()
    with pytest.raises(ValidationError, match="folder"):
        validate_mkv_path(str(folder))


def test_validate_mkv_path_rejects_non_mkv_extension(tmp_path: Path) -> None:
    """Files without .mkv extension raise ValidationError."""
    mp4_file = tmp_path / "video.mp4"
    mp4_file.write_bytes(b"1234")
    with pytest.raises(ValidationError, match=r"\.mkv"):
        validate_mkv_path(str(mp4_file))


def test_validate_mkv_path_maps_locked_or_permission_denied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PermissionError or Windows sharing violation maps to FileAccessError."""
    mkv_file = tmp_path / "locked.mkv"
    mkv_file.write_bytes(b"\x1a\x45\xdf\xa3")

    def fake_open(*_args: object, **_kwargs: object) -> object:
        err = OSError("Sharing violation")
        err.winerror = 32  # type: ignore[attr-defined]
        raise err

    monkeypatch.setattr("builtins.open", fake_open)
    with pytest.raises(FileAccessError, match="locked|permission"):
        validate_mkv_path(str(mkv_file))


def test_to_os_open_path_adds_windows_long_path_prefix(monkeypatch: pytest.MonkeyPatch) -> None:
    """Paths >= 248 chars on Windows get the \\\\?\\ extended-length prefix."""
    monkeypatch.setattr("utils.path_validator.os.name", "nt")
    long_path = Path("C:\\" + ("a" * 260) + "\\movie.mkv")
    converted = to_os_open_path(long_path)
    assert converted.startswith("\\\\?\\")
    assert converted.endswith("movie.mkv")
    assert os.path.isabs(str(long_path))
