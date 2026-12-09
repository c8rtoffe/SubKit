"""OpenRouter-backed SRT translation service with token and cost tracking."""

from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import re
from typing import Any, Optional, Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from config import AppConfig
from utils.errors import (
    ConfigurationError,
    EmptySubtitlesError,
    TranslationError,
    ValidationError,
)
from utils.path_validator import map_os_error, to_os_open_path
from utils.secret_store import has_openrouter_api_key, load_openrouter_api_key

logger = logging.getLogger(__name__)

MAX_MODEL_ID_LENGTH: int = 120
MAX_SRT_FILE_BYTES: int = 10 * 1024 * 1024
OPENROUTER_CREDITS_TIMEOUT_SECONDS: int = 10
SRT_BLOCK_SPLIT_RE = re.compile(r"\r?\n(?:[ \t]*\r?\n)+")
JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

TARGET_LANGUAGES: tuple[dict[str, str], ...] = (
    {"code": "si", "name": "Sinhala"},
    {"code": "en", "name": "English"},
    {"code": "ta", "name": "Tamil"},
    {"code": "hi", "name": "Hindi"},
    {"code": "ja", "name": "Japanese"},
    {"code": "ko", "name": "Korean"},
    {"code": "zh", "name": "Chinese (Simplified)"},
    {"code": "es", "name": "Spanish"},
    {"code": "fr", "name": "French"},
    {"code": "de", "name": "German"},
    {"code": "ar", "name": "Arabic"},
)

SUGGESTED_MODELS: tuple[dict[str, str], ...] = (
    {"id": "deepseek/deepseek-v4.1-flash", "label": "DeepSeek: V4.1 Flash"},
    {"id": "google/gemini-2.5-flash", "label": "Google: Gemini 2.5 Flash"},
    {"id": "openai/gpt-4o-mini", "label": "OpenAI: GPT-4o mini"},
)

_LANGUAGE_MAP: dict[str, str] = {item["code"]: item["name"] for item in TARGET_LANGUAGES}


@dataclass(frozen=True)
class TranslationUsage:
    """Aggregated token usage and USD cost reported by OpenRouter."""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: Optional[float]


@dataclass(frozen=True)
class TranslationResult:
    """Translated SRT output plus metadata and usage accounting."""

    translated_srt: str
    cue_count: int
    model: str
    target_language_code: str
    target_language_name: str
    usage: TranslationUsage
    fallback_count: int = 0


def is_api_key_configured() -> bool:
    """Return True if an OpenRouter API key is available from env or secure storage."""
    return has_openrouter_api_key()


def fetch_openrouter_credits(config: AppConfig) -> Optional[dict[str, float]]:
    """Fetch total_credits, total_usage, and remaining_credits from OpenRouter."""
    api_key = load_openrouter_api_key()
    if not api_key:
        return None

    url = f"{config.openrouter_base_url.rstrip('/')}/credits"
    req = Request(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "HTTP-Referer": f"http://{config.host}:{config.port}",
            "X-Title": "SubKit",
        },
        method="GET",
    )
    try:
        with urlopen(req, timeout=OPENROUTER_CREDITS_TIMEOUT_SECONDS) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        data = payload.get("data")
        if not isinstance(data, dict):
            return None
        total_credits = float(data.get("total_credits") or 0.0)
        total_usage = float(data.get("total_usage") or 0.0)
        remaining = max(0.0, total_credits - total_usage)
        return {
            "total_credits": total_credits,
            "total_usage": total_usage,
            "remaining_credits": remaining,
        }
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        logger.info("Could not fetch OpenRouter credits: %s", exc)
        return None


def parse_srt_blocks(srt_text: str) -> list[tuple[int, str, str]]:
    """Parse valid SRT text into (cue_index, timestamp_line, body_text) tuples."""
    blocks: list[tuple[int, str, str]] = []
    for raw_block in SRT_BLOCK_SPLIT_RE.split(srt_text.strip()):
        lines = [line.rstrip("\r") for line in raw_block.split("\n")]
        if len(lines) < 3:
            continue
        try:
            cue_index = int(lines[0].strip())
        except ValueError:
            continue
        timing_line = lines[1].strip()
        if "-->" not in timing_line:
            continue
        body = "\n".join(line for line in lines[2:] if line.strip()).strip()
        if not body:
            continue
        blocks.append((cue_index, timing_line, body))
    return blocks


def build_srt_from_blocks(blocks: Sequence[tuple[int, str, str]]) -> str:
    """Serialize (cue_index, timestamp_line, body_text) tuples back into SRT."""
    parts = [f"{idx}\n{timing}\n{body}\n\n" for idx, timing, body in blocks]
    return "".join(parts)


def _decode_srt_bytes(raw_bytes: bytes) -> str:
    """Decode raw subtitle bytes handling UTF-8 BOM, UTF-16 BOM/LE/BE, and cp1252."""
    if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw_bytes.decode("utf-16", errors="replace")
    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        if b"\x00" in raw_bytes[:512]:
            return raw_bytes.decode("utf-16-le", errors="replace").lstrip("\ufeff")
        return raw_bytes.decode("cp1252", errors="replace")

    if "\x00" in decoded[:512]:
        return raw_bytes.decode("utf-16-le", errors="replace").lstrip("\ufeff")
    return decoded


def read_srt_file(srt_path: Path, max_bytes: int = MAX_SRT_FILE_BYTES) -> tuple[str, int]:
    """Read an existing .srt file safely and return (decoded_text, valid_cue_count)."""
    open_path = to_os_open_path(srt_path)
    limit_mb = max(1, round(max_bytes / (1024 * 1024)))
    try:
        file_size = os.stat(open_path).st_size
        if file_size > max_bytes:
            raise ValidationError(f"This .srt file is larger than the {limit_mb} MB limit.")
        with open(open_path, "rb") as handle:
            raw_bytes = handle.read(max_bytes + 1)
    except OSError as exc:
        raise map_os_error(exc) from exc

    if len(raw_bytes) > max_bytes:
        raise ValidationError(f"This .srt file is larger than the {limit_mb} MB limit.")

    decoded = _decode_srt_bytes(raw_bytes)
    blocks = parse_srt_blocks(decoded)
    if not blocks:
        raise EmptySubtitlesError(
            "This .srt file does not contain any valid subtitle entries."
        )
    return decoded, len(blocks)


def resolve_target_language(raw_language: Any) -> tuple[str, str]:
    """Validate and resolve a target language code or name into (code, display_name)."""
    if not isinstance(raw_language, str) or not raw_language.strip():
        raise ValidationError("Please select a target language for translation.")

    cleaned = raw_language.strip()
    lower = cleaned.lower()
    if lower in _LANGUAGE_MAP:
        return lower, _LANGUAGE_MAP[lower]

    for item in TARGET_LANGUAGES:
        if item["name"].lower() == lower:
            return item["code"], item["name"]

    raise ValidationError(f"Unsupported target language '{cleaned}'.")


def validate_model_id(raw_model: Any, default_model: str) -> str:
    """Validate an OpenRouter model identifier string."""
    if raw_model is None:
        return default_model
    if not isinstance(raw_model, str):
        raise ValidationError("Model name must be a text string.")

    cleaned = raw_model.strip()
    if not cleaned:
        return default_model
    if len(cleaned) > MAX_MODEL_ID_LENGTH:
        raise ValidationError("Model name is too long.")
    if any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() for ch in cleaned):
        raise ValidationError("Model name contains invalid whitespace or control characters.")
    return cleaned


def _strip_json_fences(raw_text: str) -> str:
    """Strip optional markdown code fences surrounding JSON output."""
    return JSON_FENCE_RE.sub("", raw_text.strip()).strip()


def _parse_json_object_response(raw_content: str) -> Any:
    """Parse a JSON object from model output, tolerating markdown fences or preamble."""
    cleaned = _strip_json_fences(raw_content)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        first_brace = cleaned.find("{")
        last_brace = cleaned.rfind("}")
        if first_brace != -1 and last_brace > first_brace:
            return json.loads(cleaned[first_brace : last_brace + 1])
        raise


def _extract_cost(usage_obj: dict[str, Any]) -> Optional[float]:
    """Safely extract numeric USD cost from an OpenRouter usage object."""
    raw_cost = usage_obj.get("cost")
    if isinstance(raw_cost, (int, float)) and not isinstance(raw_cost, bool):
        return float(raw_cost)
    return None


def _map_http_error(exc: HTTPError) -> TranslationError:
    """Map an OpenRouter HTTP error to a clear user-facing error without leaking secrets."""
    status = exc.code
    if status in (401, 403):
        return TranslationError(
            "OpenRouter rejected your API key. Check your saved API key or OPENROUTER_API_KEY.",
            status_code=401,
        )
    if status == 402:
        return TranslationError(
            "OpenRouter returned insufficient credits (402) for this request.",
            status_code=402,
        )
    if status == 404:
        return TranslationError(
            "The selected model was not found on OpenRouter. Verify the model ID and try again.",
            status_code=404,
        )
    if status == 429:
        return TranslationError(
            "OpenRouter rate limit reached. Please wait a moment and try again.",
            status_code=429,
        )
    return TranslationError(
        f"OpenRouter returned an error (HTTP {status}) while translating subtitles.",
        status_code=502,
    )


class OpenRouterTranslationService:
    """Translates SRT subtitles using OpenRouter's OpenAI-compatible Chat API."""

    def __init__(self, config: AppConfig) -> None:
        self._config = config

    def translate_srt(
        self,
        srt_text: str,
        *,
        target_language: Any = "si",
        model: Any = None,
    ) -> TranslationResult:
        """Translate all cues in srt_text via OpenRouter and return translated SRT + usage."""
        api_key = load_openrouter_api_key()
        if not api_key:
            raise ConfigurationError(
                "No OpenRouter API key is saved. Enter your API key in the Translate tab or set OPENROUTER_API_KEY."
            )

        lang_code, lang_name = resolve_target_language(target_language)
        model_id = validate_model_id(model, self._config.default_translation_model)
        blocks = parse_srt_blocks(srt_text)
        if not blocks:
            raise ValidationError("No subtitle cues found to translate.")

        batch_size = max(1, self._config.translation_batch_size)
        translated_blocks: list[tuple[int, str, str]] = []
        total_prompt = 0
        total_completion = 0
        total_tokens = 0
        total_cost: Optional[float] = 0.0
        cost_known = True
        fallback_count = 0

        for start in range(0, len(blocks), batch_size):
            batch = blocks[start : start + batch_size]
            cue_map = {
                str(start + offset + 1): body
                for offset, (_cue_idx, _timing, body) in enumerate(batch)
            }

            translated_map, batch_usage = self._translate_batch(
                api_key=api_key,
                model_id=model_id,
                target_language_name=lang_name,
                cue_map=cue_map,
            )

            for offset, (_cue_idx, timing, original_body) in enumerate(batch):
                seq_idx = start + offset + 1
                raw_translated = translated_map.get(str(seq_idx))
                if isinstance(raw_translated, str) and raw_translated.strip():
                    final_body = raw_translated.strip()
                else:
                    final_body = original_body
                    fallback_count += 1
                translated_blocks.append((seq_idx, timing, final_body))

            total_prompt += batch_usage.prompt_tokens
            total_completion += batch_usage.completion_tokens
            total_tokens += batch_usage.total_tokens
            if batch_usage.cost_usd is None:
                cost_known = False
            elif total_cost is not None:
                total_cost += batch_usage.cost_usd

        if fallback_count > 0:
            logger.warning(
                "Translation via %s kept original text for %d/%d cues due to missing model keys.",
                model_id,
                fallback_count,
                len(translated_blocks),
            )

        return TranslationResult(
            translated_srt=build_srt_from_blocks(translated_blocks),
            cue_count=len(translated_blocks),
            model=model_id,
            target_language_code=lang_code,
            target_language_name=lang_name,
            usage=TranslationUsage(
                prompt_tokens=total_prompt,
                completion_tokens=total_completion,
                total_tokens=total_tokens,
                cost_usd=total_cost if cost_known else None,
            ),
            fallback_count=fallback_count,
        )

    def _translate_batch(
        self,
        *,
        api_key: str,
        model_id: str,
        target_language_name: str,
        cue_map: dict[str, str],
    ) -> tuple[dict[str, str], TranslationUsage]:
        """Send one batch of subtitle cues to OpenRouter Chat Completions."""
        url = f"{self._config.openrouter_base_url.rstrip('/')}/chat/completions"
        system_prompt = (
            f"You are a professional subtitle translator. Translate every subtitle line in the provided JSON object "
            f"into natural {target_language_name}. "
            "Preserve line breaks (\\n) and any simple formatting tags like <i>...</i> inside each cue. "
            "Return ONLY a valid JSON object with the exact same numeric string keys and translated string values."
        )
        request_payload: dict[str, Any] = {
            "model": model_id,
            "temperature": 0.2,
            "reasoning": {"enabled": False},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(cue_map, ensure_ascii=False)},
            ],
        }
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": f"http://{self._config.host}:{self._config.port}",
            "X-Title": "SubKit",
        }

        def _send(payload: dict[str, Any]) -> str:
            req = Request(
                url,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urlopen(req, timeout=self._config.openrouter_timeout_seconds) as resp:
                return resp.read().decode("utf-8")

        try:
            raw_body = _send(request_payload)
        except HTTPError as exc:
            if exc.code == 400 and "reasoning" in request_payload:
                logger.info("Model %s rejected reasoning parameter; retrying without it.", model_id)
                fallback_payload = {k: v for k, v in request_payload.items() if k != "reasoning"}
                try:
                    raw_body = _send(fallback_payload)
                except HTTPError as retry_exc:
                    logger.warning("OpenRouter HTTP error %d for model %s", retry_exc.code, model_id)
                    raise _map_http_error(retry_exc) from retry_exc
                except (URLError, TimeoutError, OSError) as retry_exc:
                    logger.warning("OpenRouter network error for model %s: %s", model_id, retry_exc)
                    raise TranslationError(
                        "Could not reach OpenRouter. Check your internet connection and try again."
                    ) from retry_exc
            else:
                logger.warning("OpenRouter HTTP error %d for model %s", exc.code, model_id)
                raise _map_http_error(exc) from exc
        except (URLError, TimeoutError, OSError) as exc:
            logger.warning("OpenRouter network error for model %s: %s", model_id, exc)
            raise TranslationError(
                "Could not reach OpenRouter. Check your internet connection and try again."
            ) from exc

        try:
            parsed_resp = json.loads(raw_body)
            content = parsed_resp["choices"][0]["message"]["content"]
            translated_obj = _parse_json_object_response(content)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            logger.warning("Unexpected OpenRouter response format for model %s: %s", model_id, exc)
            raise TranslationError(
                "The selected model returned an unreadable response. Try again or pick a different model."
            ) from exc

        if not isinstance(translated_obj, dict):
            raise TranslationError(
                "The selected model did not return valid translated subtitle entries."
            )

        usage_raw = parsed_resp.get("usage")
        usage_dict = usage_raw if isinstance(usage_raw, dict) else {}
        usage = TranslationUsage(
            prompt_tokens=int(usage_dict.get("prompt_tokens") or 0),
            completion_tokens=int(usage_dict.get("completion_tokens") or 0),
            total_tokens=int(usage_dict.get("total_tokens") or 0),
            cost_usd=_extract_cost(usage_dict),
        )
        normalized_map = {str(k): str(v) for k, v in translated_obj.items() if v is not None}
        return normalized_map, usage
