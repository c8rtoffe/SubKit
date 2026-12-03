"""Validation and normalization helpers for Windows MKV file paths."""

import os
from pathlib import Path
import stat
from typing import Optional

from utils.errors import (
    FileAccessError,
    FileNotFoundAppError,
    SubtitleAppError,
    ValidationError,
)

WINDOWS_LONG_PATH_THRESHOLD: int = 248
WINDOWS_ACCESS_DENIED_ERR: int = 5
WINDOWS_SHARING_VIOLATION_ERR: int = 32
WINDOWS_LOCK_VIOLATION_ERR: int = 33
WINDOWS_FILE_NOT_FOUND_ERR: int = 2
WINDOWS_PATH_NOT_FOUND_ERR: int = 3
WINDOWS_NOT_READY_ERR: int = 21
WINDOWS_INVALID_NAME_ERR: int = 123
WINDOWS_LOCK_ERRORS: frozenset[int] = frozenset(
    {
        WINDOWS_ACCESS_DENIED_ERR,
        WINDOWS_SHARING_VIOLATION_ERR,
        WINDOWS_LOCK_VIOLATION_ERR,
    }
)
WINDOWS_MISSING_ERRORS: frozenset[int] = frozenset(
    {
        WINDOWS_FILE_NOT_FOUND_ERR,
        WINDOWS_PATH_NOT_FOUND_ERR,
        WINDOWS_NOT_READY_ERR,
    }
)


def normalize_user_path(raw_path: Optional[str]) -> str:
    """Strip surrounding whitespace and outer quotes, rejecting control characters."""
    if not isinstance(raw_path, str):
        raise ValidationError("Please select a valid file path.")

    cleaned = raw_path.strip()
    if len(cleaned) >= 2 and (
        (cleaned[0] == '"' and cleaned[-1] == '"')
        or (cleaned[0] == "'" and cleaned[-1] == "'")
    ):
        cleaned = cleaned[1:-1].strip()

    if not cleaned:
        raise ValidationError("Please select a valid file path.")

    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise ValidationError("The file path contains invalid control characters.")

    return cleaned


def to_os_open_path(path: Path) -> str:
    """Convert a Path to an OS-safe string, adding Windows long-path prefix if needed."""
    path_str = str(path)
    if os.name != "nt" or path_str.startswith("\\\\?\\"):
        return path_str

    abs_path = os.path.abspath(path_str)
    if len(abs_path) < WINDOWS_LONG_PATH_THRESHOLD:
        return path_str

    if abs_path.startswith("\\\\"):
        return "\\\\?\\UNC\\" + abs_path.lstrip("\\")
    return "\\\\?\\" + abs_path


def map_os_error(exc: OSError) -> SubtitleAppError:
    """Map an OSError from stat/open to a safe user-facing SubtitleAppError."""
    winerror = getattr(exc, "winerror", None)
    if isinstance(exc, FileNotFoundError) or winerror in WINDOWS_MISSING_ERRORS:
        return FileNotFoundAppError(
            "The specified file could not be found. Check the path and try again."
        )
    if isinstance(exc, PermissionError) or winerror in WINDOWS_LOCK_ERRORS:
        return FileAccessError(
            "Cannot read this file because permission was denied or it is locked by another program."
        )
    if winerror == WINDOWS_INVALID_NAME_ERR or isinstance(exc, ValueError):
        return ValidationError("The entered file path format is not valid.")
    return FileAccessError(
        "The file could not be accessed. Make sure it is readable and not in use."
    )


def validate_mkv_path(
    raw_path: Optional[str],
    allowed_extensions: tuple[str, ...] = (".mkv",),
) -> Path:
    """Validate that raw_path points to a readable, existing file with an allowed extension."""
    normalized = normalize_user_path(raw_path)
    path = Path(normalized)
    open_path = to_os_open_path(path)

    try:
        file_stat = os.stat(open_path)
    except OSError as exc:
        raise map_os_error(exc) from exc
    except ValueError as exc:
        raise ValidationError("The entered file path format is not valid.") from exc

    normalized_exts = tuple(ext.lower() for ext in allowed_extensions)
    expected = ", ".join(normalized_exts)

    if stat.S_ISDIR(file_stat.st_mode):
        raise ValidationError(
            f"The path points to a folder, not a file. Please select a {expected} file."
        )

    if not stat.S_ISREG(file_stat.st_mode):
        raise ValidationError("The specified path is not a regular file.")

    if path.suffix.lower() not in normalized_exts:
        raise ValidationError(
            f"Only {expected} files are supported. Please select a file ending in {expected}."
        )

    try:
        with open(open_path, "rb") as handle:
            handle.read(1)
    except OSError as exc:
        raise map_os_error(exc) from exc

    return path


def validate_srt_path(raw_path: Optional[str]) -> Path:
    """Validate that raw_path points to a readable, existing .srt file."""
    return validate_mkv_path(raw_path, allowed_extensions=(".srt",))
