"""Application configuration settings for the local MKV subtitle extractor."""

from dataclasses import dataclass
import os
from pathlib import Path

BASE_DIR: Path = Path(__file__).resolve().parent

DEFAULT_HOST: str = "127.0.0.1"
DEFAULT_PORT: int = 5000
MIN_PORT: int = 1
MAX_PORT: int = 65535
DEFAULT_LOG_MAX_BYTES: int = 1_048_576
DEFAULT_LOG_BACKUP_COUNT: int = 3
DEFAULT_SUBTITLE_DURATION_MS: int = 3000
DEFAULT_MAX_STEM_LENGTH: int = 180
DEFAULT_OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_TIMEOUT_SECONDS: int = 90
DEFAULT_TRANSLATION_BATCH_SIZE: int = 40
DEFAULT_TRANSLATION_MODEL: str = "deepseek/deepseek-v4.1-flash"
DEFAULT_MAX_SRT_FILE_BYTES: int = 10 * 1024 * 1024


def _parse_int_env(
    env_name: str,
    default: int,
    *,
    minimum: int,
    maximum: int | None = None,
) -> int:
    """Parse a bounded integer environment variable, falling back to default."""
    raw = os.environ.get(env_name, "").strip()
    if not raw:
        return default
    try:
        parsed = int(raw)
    except ValueError:
        return default
    if parsed < minimum or (maximum is not None and parsed > maximum):
        return default
    return parsed


@dataclass(frozen=True)
class AppConfig:
    """Immutable configuration for the Flask server and subtitle service."""

    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    debug: bool = False
    log_file: Path = BASE_DIR / "logs" / "app.log"
    log_max_bytes: int = DEFAULT_LOG_MAX_BYTES
    log_backup_count: int = DEFAULT_LOG_BACKUP_COUNT
    allowed_extensions: tuple[str, ...] = (".mkv",)
    default_subtitle_duration_ms: int = DEFAULT_SUBTITLE_DURATION_MS
    max_filename_stem_length: int = DEFAULT_MAX_STEM_LENGTH
    allowed_hosts: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
    openrouter_base_url: str = DEFAULT_OPENROUTER_BASE_URL
    openrouter_timeout_seconds: int = DEFAULT_OPENROUTER_TIMEOUT_SECONDS
    translation_batch_size: int = DEFAULT_TRANSLATION_BATCH_SIZE
    default_translation_model: str = DEFAULT_TRANSLATION_MODEL
    max_srt_file_bytes: int = DEFAULT_MAX_SRT_FILE_BYTES


def load_config() -> AppConfig:
    """Load application configuration, honoring optional validated env overrides."""
    port = _parse_int_env("MKV_EXTRACTOR_PORT", DEFAULT_PORT, minimum=MIN_PORT, maximum=MAX_PORT)
    timeout_seconds = _parse_int_env(
        "DEFAULT_OPENROUTER_TIMEOUT_SECONDS",
        DEFAULT_OPENROUTER_TIMEOUT_SECONDS,
        minimum=5,
        maximum=600,
    )
    batch_size = _parse_int_env(
        "DEFAULT_TRANSLATION_BATCH_SIZE",
        DEFAULT_TRANSLATION_BATCH_SIZE,
        minimum=1,
        maximum=200,
    )
    max_srt_bytes = _parse_int_env(
        "MAX_SRT_FILE_BYTES",
        DEFAULT_MAX_SRT_FILE_BYTES,
        minimum=1024,
    )
    raw_model = os.environ.get("DEFAULT_TRANSLATION_MODEL", "").strip()
    default_model = (
        raw_model
        if raw_model and len(raw_model) <= 120 and not any(ch.isspace() or ord(ch) < 32 for ch in raw_model)
        else DEFAULT_TRANSLATION_MODEL
    )
    return AppConfig(
        port=port,
        openrouter_timeout_seconds=timeout_seconds,
        translation_batch_size=batch_size,
        default_translation_model=default_model,
        max_srt_file_bytes=max_srt_bytes,
    )
