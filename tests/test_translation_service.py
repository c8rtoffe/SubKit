"""Unit tests for OpenRouterTranslationService and SRT batch parsing."""

import io
import json
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
import pytest

from config import AppConfig
from services.translation_service import (
    OpenRouterTranslationService,
    build_srt_from_blocks,
    parse_srt_blocks,
    read_srt_file,
)
from utils.errors import (
    ConfigurationError,
    EmptySubtitlesError,
    TranslationError,
    ValidationError,
)


class _FakeHTTPResponse:
    """Minimal context-manager mock for urllib.request.urlopen."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self._body = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        return None


def test_parse_and_build_srt_blocks_round_trip() -> None:
    """Valid multi-line SRT blocks parse cleanly and preserve exact timestamps."""
    sample = (
        "1\n00:00:01,000 --> 00:00:03,000\nHello world\nLine two\n\n"
        "2\n00:00:04,500 --> 00:00:06,000\nGoodbye\n\n"
    )
    blocks = parse_srt_blocks(sample)
    assert len(blocks) == 2
    assert blocks[0] == (1, "00:00:01,000 --> 00:00:03,000", "Hello world\nLine two")
    assert build_srt_from_blocks(blocks) == sample


def test_translate_requires_api_key(
    app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing OPENROUTER_API_KEY raises ConfigurationError."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    service = OpenRouterTranslationService(app_config)

    with pytest.raises(ConfigurationError, match="OPENROUTER_API_KEY"):
        service.translate_srt(
            "1\n00:00:01,000 --> 00:00:02,000\nHello\n\n",
            target_language="si",
        )


def test_translate_batches_cues_accumulates_tokens_and_cost(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Multiple batches aggregate prompt/completion/total tokens and USD cost."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key")
    cfg = AppConfig(translation_batch_size=1)
    calls: list[dict[str, Any]] = []

    def fake_urlopen(req: Any, timeout: int = 90) -> _FakeHTTPResponse:
        assert req.get_header("Authorization") == "Bearer sk-or-test-key"
        assert req.full_url == "https://openrouter.ai/api/v1/chat/completions"
        body = json.loads(req.data.decode("utf-8"))
        calls.append(body)
        cue_map = json.loads(body["messages"][1]["content"])
        if "1" in cue_map:
            return _FakeHTTPResponse(
                {
                    "choices": [{"message": {"content": '```json\n{"1": "ආයුබෝවන්"}\n```'}}],
                    "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30, "cost": 0.00015},
                }
            )
        return _FakeHTTPResponse(
            {
                "choices": [{"message": {"content": '{"2": "සුභ රාත්‍රියක්"}'}}],
                "usage": {"prompt_tokens": 25, "completion_tokens": 12, "total_tokens": 37, "cost": 0.00025},
            }
        )

    monkeypatch.setattr("services.translation_service.urlopen", fake_urlopen)
    service = OpenRouterTranslationService(cfg)

    srt_in = (
        "1\n00:00:01,000 --> 00:00:03,000\nHello\n\n"
        "2\n00:00:04,000 --> 00:00:06,000\nGood night\n\n"
    )
    result = service.translate_srt(
        srt_in,
        target_language="si",
        model="deepseek/deepseek-v4.1-flash",
    )

    assert len(calls) == 2
    assert calls[0]["reasoning"] == {"enabled": False}
    assert result.cue_count == 2
    assert result.model == "deepseek/deepseek-v4.1-flash"
    assert result.target_language_code == "si"
    assert "1\n00:00:01,000 --> 00:00:03,000\nආයුබෝවන්\n\n" in result.translated_srt
    assert "2\n00:00:04,000 --> 00:00:06,000\nසුභ රාත්‍රියක්\n\n" in result.translated_srt
    assert result.usage.prompt_tokens == 45
    assert result.usage.completion_tokens == 22
    assert result.usage.total_tokens == 67
    assert result.usage.cost_usd == pytest.approx(0.0004)


def test_translate_maps_http_errors_and_invalid_inputs(
    app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """OpenRouter 401/429 errors and invalid language/model inputs raise clean errors."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key")
    service = OpenRouterTranslationService(app_config)

    with pytest.raises(ValidationError):
        service.translate_srt("1\n00:00:01,000 --> 00:00:02,000\nHi\n\n", target_language="xx")
    with pytest.raises(ValidationError):
        service.translate_srt(
            "1\n00:00:01,000 --> 00:00:02,000\nHi\n\n",
            target_language="si",
            model="openai/gpt-4o-mini",
        )

    def raise_401(_req: Any, timeout: int = 90) -> object:
        raise HTTPError(
            url="https://openrouter.ai/api/v1/chat/completions",
            code=401,
            msg="Unauthorized",
            hdrs=None,  # type: ignore[arg-type]
            fp=io.BytesIO(b""),
        )

    monkeypatch.setattr("services.translation_service.urlopen", raise_401)
    with pytest.raises(TranslationError, match="API key"):
        service.translate_srt(
            "1\n00:00:01,000 --> 00:00:02,000\nHi\n\n",
            target_language="si",
        )


def test_read_srt_file_handles_bom_and_rejects_empty_srt(tmp_path: Path) -> None:
    """Valid UTF-8 BOM .srt files parse cleanly; empty/invalid .srt raises EmptySubtitlesError."""
    valid_srt = tmp_path / "Sample.srt"
    valid_srt.write_bytes(
        "\ufeff1\n00:00:01,000 --> 00:00:03,000\nHello world\n\n".encode("utf-8")
    )
    text, count = read_srt_file(valid_srt)
    assert count == 1
    assert "Hello world" in text

    empty_srt = tmp_path / "Empty.srt"
    empty_srt.write_text("not valid srt content", encoding="utf-8")
    with pytest.raises(EmptySubtitlesError):
        read_srt_file(empty_srt)


def test_translate_preserves_all_cues_when_input_has_duplicate_cue_numbers(
    app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Duplicate cue numbers in input SRT must not collide or drop lines."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key")

    def fake_urlopen(req: Any, timeout: int = 90) -> _FakeHTTPResponse:
        body = json.loads(req.data.decode("utf-8"))
        cue_map = json.loads(body["messages"][1]["content"])
        assert cue_map == {"1": "First line", "2": "Second line"}
        return _FakeHTTPResponse(
            {
                "choices": [{"message": {"content": '{"1": "පළමු පේළිය", "2": "දෙවන පේළිය"}'}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20, "cost": 0.0001},
            }
        )

    monkeypatch.setattr("services.translation_service.urlopen", fake_urlopen)
    service = OpenRouterTranslationService(app_config)
    srt_dup = (
        "1\n00:00:01,000 --> 00:00:02,000\nFirst line\n\n"
        "1\n00:00:03,000 --> 00:00:04,000\nSecond line\n\n"
    )
    result = service.translate_srt(srt_dup, target_language="si")
    assert result.cue_count == 2
    assert "1\n00:00:01,000 --> 00:00:02,000\nපළමු පේළිය\n\n" in result.translated_srt
    assert "2\n00:00:03,000 --> 00:00:04,000\nදෙවන පේළිය\n\n" in result.translated_srt


def test_parse_srt_handles_whitespace_blank_lines_and_utf16_files(tmp_path: Path) -> None:
    """Whitespace-only separator lines split cues cleanly, and UTF-16 BOM SRT files decode properly."""
    spaced = (
        "1\n00:00:01,000 --> 00:00:02,000\nCue one\n"
        "   \n"
        "2\n00:00:03,000 --> 00:00:04,000\nCue two\n\n"
    )
    blocks = parse_srt_blocks(spaced)
    assert len(blocks) == 2

    utf16_srt = tmp_path / "Utf16.srt"
    utf16_srt.write_bytes(spaced.encode("utf-16"))
    decoded, count = read_srt_file(utf16_srt)
    assert count == 2
    assert "Cue one" in decoded


def test_translate_tracks_fallback_count_and_extracts_embedded_json(
    app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing translated cue keys increment fallback_count and preamble around JSON is ignored."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key")

    def fake_urlopen(_req: Any, timeout: int = 90) -> _FakeHTTPResponse:
        return _FakeHTTPResponse(
            {
                "choices": [
                    {"message": {"content": 'Here is the JSON:\n{"1": "හරි"}\nDone.'}}
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15, "cost": 0.0001},
            }
        )

    monkeypatch.setattr("services.translation_service.urlopen", fake_urlopen)
    service = OpenRouterTranslationService(app_config)
    srt_in = (
        "1\n00:00:01,000 --> 00:00:02,000\nOkay\n\n"
        "2\n00:00:03,000 --> 00:00:04,000\nMissed cue\n\n"
    )
    result = service.translate_srt(srt_in, target_language="si")
    assert result.cue_count == 2
    assert result.fallback_count == 1
    assert "හරි" in result.translated_srt
    assert "Missed cue" in result.translated_srt
