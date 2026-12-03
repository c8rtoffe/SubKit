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


def load_config() -> AppConfig:
    """Load application configuration, honoring optional validated port override."""
    raw_port = os.environ.get("MKV_EXTRACTOR_PORT", "").strip()
    port = DEFAULT_PORT
    if raw_port:
        try:
            parsed_port = int(raw_port)
        except ValueError:
            parsed_port = DEFAULT_PORT
        if MIN_PORT <= parsed_port <= MAX_PORT:
            port = parsed_port
    return AppConfig(port=port)
