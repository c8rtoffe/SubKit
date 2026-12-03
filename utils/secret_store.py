"""Secure Windows DPAPI-encrypted storage for the user's OpenRouter API key."""

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
from typing import Optional

from utils.errors import ValidationError

OPENROUTER_API_KEY_ENV: str = "OPENROUTER_API_KEY"
MIN_API_KEY_LENGTH: int = 10
MAX_API_KEY_LENGTH: int = 512
KEY_FILE_NAME: str = "openrouter.key.dpapi"


class _DataBlob(ctypes.Structure):
    """Windows DATA_BLOB structure for CryptProtectData / CryptUnprotectData."""

    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def get_secret_file_path() -> Path:
    """Return the per-user AppData path for storing the encrypted API key."""
    base = os.environ.get("LOCALAPPDATA", "").strip()
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "SubKit" / KEY_FILE_NAME


def validate_api_key(raw_key: object) -> str:
    """Validate an OpenRouter API key string without logging its value."""
    if not isinstance(raw_key, str):
        raise ValidationError("Please enter a valid OpenRouter API key.")

    cleaned = raw_key.strip()
    if len(cleaned) < MIN_API_KEY_LENGTH or len(cleaned) > MAX_API_KEY_LENGTH:
        raise ValidationError("API key length looks invalid. Check the key and try again.")
    if any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() for ch in cleaned):
        raise ValidationError("API key must not contain spaces or control characters.")
    return cleaned


def _dpapi_protect(plaintext: bytes) -> bytes:
    """Encrypt bytes for the current Windows user using CryptProtectData."""
    if os.name != "nt":
        raise OSError("Windows DPAPI is only available on Windows.")

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(plaintext, len(plaintext))
    in_blob = _DataBlob(len(plaintext), in_buf)
    out_blob = _DataBlob()

    if not crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "SubKit OpenRouter API Key",
        None,
        None,
        None,
        0,
        ctypes.byref(out_blob),
    ):
        raise ctypes.WinError()

    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _dpapi_unprotect(ciphertext: bytes) -> bytes:
    """Decrypt DPAPI bytes for the current Windows user using CryptUnprotectData."""
    if os.name != "nt":
        raise OSError("Windows DPAPI is only available on Windows.")

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(ciphertext, len(ciphertext))
    in_blob = _DataBlob(len(ciphertext), in_buf)
    out_blob = _DataBlob()

    if not crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(out_blob),
    ):
        raise ctypes.WinError()

    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def save_openrouter_api_key(raw_key: object) -> None:
    """Validate and store the OpenRouter API key encrypted via Windows DPAPI."""
    cleaned = validate_api_key(raw_key)
    encrypted = _dpapi_protect(cleaned.encode("utf-8"))
    target = get_secret_file_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encrypted)


def load_openrouter_api_key() -> Optional[str]:
    """Load the API key from OPENROUTER_API_KEY env var or the DPAPI secret file."""
    env_key = os.environ.get(OPENROUTER_API_KEY_ENV, "").strip()
    if env_key:
        return env_key

    secret_file = get_secret_file_path()
    if not secret_file.is_file():
        return None

    try:
        decrypted = _dpapi_unprotect(secret_file.read_bytes())
        value = decrypted.decode("utf-8").strip()
        return value or None
    except (OSError, UnicodeDecodeError):
        return None


def clear_openrouter_api_key() -> None:
    """Delete the locally saved DPAPI-encrypted API key file if present."""
    secret_file = get_secret_file_path()
    if secret_file.is_file():
        secret_file.unlink()


def get_api_key_source() -> str:
    """Return 'env', 'saved', or 'none' without exposing the key."""
    if os.environ.get(OPENROUTER_API_KEY_ENV, "").strip():
        return "env"
    if load_openrouter_api_key():
        return "saved"
    return "none"


def has_openrouter_api_key() -> bool:
    """Return True if an OpenRouter API key is available from env or DPAPI storage."""
    return get_api_key_source() != "none"
