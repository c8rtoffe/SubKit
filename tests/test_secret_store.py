"""Unit tests for Windows DPAPI encrypted API key storage."""

import os

import pytest

from utils.errors import ValidationError
from utils.secret_store import (
    clear_openrouter_api_key,
    get_api_key_source,
    get_secret_file_path,
    has_openrouter_api_key,
    load_openrouter_api_key,
    save_openrouter_api_key,
)


def test_save_load_and_clear_dpapi_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Saved API key is encrypted on disk, loads cleanly, and clears completely."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert has_openrouter_api_key() is False
    assert get_api_key_source() == "none"

    raw_secret = "sk-or-v1-example-secret-123456"
    save_openrouter_api_key(raw_secret)

    secret_file = get_secret_file_path()
    assert secret_file.is_file()
    if os.name == "nt":
        # Encrypted DPAPI bytes must never contain the plaintext API key
        assert raw_secret.encode("utf-8") not in secret_file.read_bytes()
    else:
        assert (secret_file.stat().st_mode & 0o777) == 0o600

    assert has_openrouter_api_key() is True
    assert get_api_key_source() == "saved"
    assert load_openrouter_api_key() == raw_secret

    clear_openrouter_api_key()
    assert not secret_file.exists()
    assert has_openrouter_api_key() is False
    assert load_openrouter_api_key() is None


@pytest.mark.parametrize("bad_key", [None, "", "short", "has space 123456", "bad\nkey123456"])
def test_save_rejects_invalid_api_keys(bad_key: object) -> None:
    """Malformed, empty, or whitespace-containing API keys are rejected."""
    with pytest.raises(ValidationError):
        save_openrouter_api_key(bad_key)
