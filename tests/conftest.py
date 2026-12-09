"""Shared pytest fixtures and synthetic EBML/MKV test data helpers."""

from pathlib import Path
import sys
from typing import Iterator

sys.dont_write_bytecode = True

from flask import Flask
from flask.testing import FlaskClient
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app
from config import AppConfig


def _ebml_elem(elem_id: bytes, payload: bytes) -> bytes:
    """Encode an EBML element with a 1-byte or 2-byte VINT size."""
    length = len(payload)
    if length < 127:
        size_bytes = bytes([0x80 | length])
    elif length < 16383:
        size_bytes = (0x4000 | length).to_bytes(2, "big")
    else:
        raise ValueError("Payload too large for test helper")
    return elem_id + size_bytes + payload


def build_minimal_mkv_bytes(
    *,
    track_number: int = 1,
    codec_id: str = "S_TEXT/UTF8",
    language: str = "si",
    track_name: str = "Sinhala",
    cue_text: str = "ආයුබෝවන්\nසාදරයෙන් පිළිගනිමු",
    cluster_time_ms: int = 1000,
    duration_ms: int = 2500,
) -> bytes:
    """Build a minimal valid Matroska binary containing one subtitle track and cue."""
    ebml_header = _ebml_elem(b"\x1a\x45\xdf\xa3", b"\x42\x86\x81\x01")

    track_entry_parts = [
        _ebml_elem(b"\x83", b"\x11"),  # TrackType = Subtitle (0x11)
        _ebml_elem(b"\xd7", bytes([track_number])),
        _ebml_elem(b"\x86", codec_id.encode("utf-8")),
    ]
    if language:
        track_entry_parts.append(_ebml_elem(b"\x22\xb5\x9d", language.encode("utf-8")))
    if track_name:
        track_entry_parts.append(_ebml_elem(b"\x53\x6e", track_name.encode("utf-8")))

    track_entry = _ebml_elem(b"\xae", b"".join(track_entry_parts))
    tracks = _ebml_elem(b"\x16\x54\xae\x6b", track_entry)

    block_payload = (
        bytes([0x80 | track_number])
        + (0).to_bytes(2, "big", signed=True)
        + b"\x00"
        + cue_text.encode("utf-8")
    )
    block_group = _ebml_elem(
        b"\xa0",
        _ebml_elem(b"\xa1", block_payload)
        + _ebml_elem(b"\x9b", duration_ms.to_bytes(2, "big")),
    )
    cluster = _ebml_elem(
        b"\x1f\x43\xb6\x75",
        _ebml_elem(b"\xe7", cluster_time_ms.to_bytes(2, "big")) + block_group,
    )
    segment = _ebml_elem(b"\x18\x53\x80\x67", tracks + cluster)
    return ebml_header + segment


@pytest.fixture(autouse=True)
def isolate_local_appdata(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep secret storage isolated inside pytest tmp_path on Windows and POSIX."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local_appdata"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg_config"))


@pytest.fixture()
def app_config(tmp_path: Path) -> AppConfig:
    """Provide an isolated AppConfig writing logs inside pytest tmp_path."""
    return AppConfig(
        host="127.0.0.1",
        port=5000,
        debug=False,
        log_file=tmp_path / "logs" / "app.log",
    )


@pytest.fixture()
def flask_app(app_config: AppConfig) -> Iterator[Flask]:
    """Create a Flask app configured for testing."""
    app = create_app(app_config)
    app.config["TESTING"] = True
    yield app


@pytest.fixture()
def client(flask_app: Flask) -> FlaskClient:
    """Create a Flask test client."""
    return flask_app.test_client()


@pytest.fixture()
def sample_mkv_path(tmp_path: Path) -> Path:
    """Write a real minimal MKV file with a UTF-8 Sinhala subtitle track."""
    mkv_file = tmp_path / "Sample Movie.mkv"
    mkv_file.write_bytes(build_minimal_mkv_bytes())
    return mkv_file
