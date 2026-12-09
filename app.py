"""Flask entry point for the local MKV subtitle extractor web application."""

import sys

sys.dont_write_bytecode = True

import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
from typing import Any, Optional
from urllib.parse import urlparse

from flask import Flask, Response, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from config import AppConfig, load_config
from services.subtitle_service import SubtitleService
from services.translation_service import (
    SUGGESTED_MODELS,
    TARGET_LANGUAGES,
    OpenRouterTranslationService,
    TranslationResult,
    fetch_openrouter_credits,
    is_api_key_configured,
    read_srt_file,
)
from utils.errors import SubtitleAppError, ValidationError
from utils.file_picker import pick_mkv_file
from utils.filename_sanitizer import build_content_disposition, build_srt_filename
from utils.path_validator import normalize_user_path, validate_srt_path
from utils.secret_store import (
    clear_openrouter_api_key,
    get_api_key_source,
    has_openrouter_api_key,
    save_openrouter_api_key,
)

logger = logging.getLogger(__name__)
LOG_FORMAT: str = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
APP_HANDLER_MARKER: str = "_mkv_extractor_handler"
ALLOWED_ORIGIN_SCHEMES: frozenset[str] = frozenset({"http", "https"})
ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


class _PlainTextLogFormatter(logging.Formatter):
    """Strip ANSI terminal color codes so log files remain clean plain text."""

    def format(self, record: logging.LogRecord) -> str:
        formatted = super().format(record)
        return ANSI_ESCAPE_RE.sub("", formatted)


def _configure_logging(config: AppConfig) -> None:
    """Configure rotating UTF-8 file logging and console logging without duplicates."""
    config.log_file.parent.mkdir(parents=True, exist_ok=True)
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    for existing in list(root_logger.handlers):
        if getattr(existing, APP_HANDLER_MARKER, False):
            root_logger.removeHandler(existing)
            existing.close()

    formatter = logging.Formatter(LOG_FORMAT)
    file_formatter = _PlainTextLogFormatter(LOG_FORMAT)

    file_handler = RotatingFileHandler(
        config.log_file,
        maxBytes=config.log_max_bytes,
        backupCount=config.log_backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(file_formatter)
    setattr(file_handler, APP_HANDLER_MARKER, True)

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(logging.WARNING)
    stream_handler.setFormatter(formatter)
    setattr(stream_handler, APP_HANDLER_MARKER, True)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(stream_handler)


def _extract_host_hostname(raw_host: str) -> Optional[str]:
    """Parse the hostname from an HTTP Host header safely."""
    cleaned = raw_host.strip()
    if not cleaned or any(ch.isspace() for ch in cleaned) or "@" in cleaned:
        return None
    try:
        parsed = urlparse(f"http://{cleaned}")
    except ValueError:
        return None
    if parsed.username is not None or parsed.password is not None:
        return None
    return parsed.hostname.lower() if parsed.hostname else None


def _is_allowed_origin(raw_origin: str, allowed_hosts: frozenset[str]) -> bool:
    """Verify an HTTP Origin header points only to a localhost HTTP(S) origin."""
    cleaned = raw_origin.strip()
    if not cleaned:
        return False
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        return False
    if parsed.scheme.lower() not in ALLOWED_ORIGIN_SCHEMES:
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    hostname = parsed.hostname.lower() if parsed.hostname else ""
    return hostname in allowed_hosts


def _forbidden_response(message: str) -> Response:
    """Return a 403 Forbidden response formatted for API or page requests."""
    if request.path.startswith("/api/"):
        response = jsonify({"error": message, "code": "forbidden_request"})
        response.status_code = 403
        return response
    return Response(message, status=403, mimetype="text/plain; charset=utf-8")


def _parse_json_object() -> dict[str, Any]:
    """Ensure the incoming request body is a valid JSON object."""
    if not request.is_json:
        raise ValidationError("Request Content-Type must be application/json.")
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")
    return payload


def _build_translated_srt_response(
    translated: TranslationResult,
    filename: str,
) -> Response:
    """Create a UTF-8 .srt download Response with token and cost headers."""
    safe_model = re.sub(r"[\r\n]", "", translated.model)
    response = Response(
        translated.translated_srt.encode("utf-8"),
        status=200,
        mimetype="text/plain; charset=utf-8",
    )
    response.headers["Content-Disposition"] = build_content_disposition(filename)
    response.headers["X-Subtitle-Entries"] = str(translated.cue_count)
    response.headers["X-Translation-Model"] = safe_model
    response.headers["X-Tokens-Prompt"] = str(translated.usage.prompt_tokens)
    response.headers["X-Tokens-Completion"] = str(
        translated.usage.completion_tokens
    )
    response.headers["X-Tokens-Total"] = str(translated.usage.total_tokens)
    response.headers["X-Translation-Cost-USD"] = (
        f"{translated.usage.cost_usd:.6f}"
        if translated.usage.cost_usd is not None
        else "unknown"
    )
    response.headers["X-Translation-Fallback-Cues"] = str(translated.fallback_count)
    return response


def create_app(config: Optional[AppConfig] = None) -> Flask:
    """Create and configure the Flask application instance."""
    cfg = config or load_config()
    _configure_logging(cfg)

    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config["APP_CONFIG"] = cfg
    app.config["JSON_AS_ASCII"] = False
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    subtitle_service = SubtitleService(cfg)
    translation_service = OpenRouterTranslationService(cfg)

    @app.before_request
    def enforce_local_only_request() -> Optional[Response]:
        """Reject non-localhost Host headers and cross-site API requests."""
        hostname = _extract_host_hostname(request.host)
        if hostname not in cfg.allowed_hosts:
            logger.warning("Rejected request with disallowed Host header: %r", request.host)
            return _forbidden_response("Requests are only accepted via localhost.")

        if request.path.startswith("/api/"):
            sec_fetch_site = request.headers.get("Sec-Fetch-Site", "").strip().lower()
            if sec_fetch_site == "cross-site":
                logger.warning("Rejected cross-site API request to %s", request.path)
                return _forbidden_response("Cross-site requests are not allowed.")

            origin = request.headers.get("Origin")
            if origin is not None and not _is_allowed_origin(origin, cfg.allowed_hosts):
                logger.warning("Rejected API request with disallowed Origin: %r", origin)
                return _forbidden_response("Cross-origin requests are not allowed.")

            referer = request.headers.get("Referer")
            if referer is not None and not _is_allowed_origin(referer, cfg.allowed_hosts):
                logger.warning("Rejected API request with disallowed Referer: %r", referer)
                return _forbidden_response("Cross-origin requests are not allowed.")

        return None

    @app.after_request
    def apply_security_headers(response: Response) -> Response:
        """Attach defensive security headers to every HTTP response."""
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "script-src 'self' https://cdn.tailwindcss.com https://cdn.jsdelivr.net; "
            "object-src 'none'; "
            "frame-ancestors 'none'"
        )
        if request.path == "/" or request.path.startswith(("/api/", "/static/")):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def index() -> str:
        """Render the single-page local web interface."""
        return render_template("index.html")

    @app.post("/api/browse")
    def browse_mkv() -> Response:
        """Open a native local file picker and return the selected MKV path."""
        selected_path = pick_mkv_file()
        return jsonify(
            {
                "file_path": selected_path,
                "cancelled": selected_path is None,
            }
        )

    @app.post("/api/scan")
    def scan_mkv() -> Response:
        """Scan an MKV file path and return its subtitle track metadata as JSON."""
        payload = _parse_json_object()
        mkv_path, tracks = subtitle_service.scan_tracks(payload.get("file_path"))
        return jsonify(
            {
                "file_name": mkv_path.name,
                "tracks": [track.to_dict() for track in tracks],
                "supported_count": sum(1 for track in tracks if track.supported),
                "total_count": len(tracks),
            }
        )

    @app.post("/api/extract")
    def extract_srt() -> Response:
        """Extract the selected subtitle track and return it as a UTF-8 .srt download."""
        payload = _parse_json_object()
        result = subtitle_service.extract_track_as_srt(
            payload.get("file_path"),
            payload.get("track_number"),
        )
        response = Response(
            result.srt_content.encode("utf-8"),
            status=200,
            mimetype="text/plain; charset=utf-8",
        )
        response.headers["Content-Disposition"] = build_content_disposition(
            result.filename
        )
        response.headers["X-Subtitle-Entries"] = str(result.entry_count)
        return response

    @app.get("/api/translate/config")
    def translate_config() -> Response:
        """Return non-secret OpenRouter translation options and API key availability."""
        return jsonify(
            {
                "api_key_configured": is_api_key_configured(),
                "api_key_source": get_api_key_source(),
                "storage_mode": "dpapi" if os.name == "nt" else "local_file",
                "languages": list(TARGET_LANGUAGES),
                "models": list(SUGGESTED_MODELS),
                "default_model": cfg.default_translation_model,
            }
        )

    @app.post("/api/translate/api-key")
    def save_api_key_route() -> Response:
        """Encrypt and save the user's OpenRouter API key via Windows DPAPI."""
        payload = _parse_json_object()
        save_openrouter_api_key(payload.get("api_key"))
        logger.info("Saved OpenRouter API key to secure local DPAPI storage.")
        return jsonify(
            {
                "api_key_configured": True,
                "api_key_source": get_api_key_source(),
            }
        )

    @app.delete("/api/translate/api-key")
    def delete_api_key_route() -> Response:
        """Remove the locally saved OpenRouter API key."""
        clear_openrouter_api_key()
        logger.info("Cleared saved OpenRouter API key.")
        return jsonify(
            {
                "api_key_configured": has_openrouter_api_key(),
                "api_key_source": get_api_key_source(),
            }
        )

    @app.get("/api/translate/credits")
    def translate_credits() -> Response:
        """Return remaining OpenRouter account credits without exposing the API key."""
        credits_info = fetch_openrouter_credits(cfg)
        if credits_info is None:
            return jsonify({"available": False, "remaining_usd": None})
        return jsonify(
            {
                "available": True,
                "remaining_usd": credits_info["remaining_credits"],
                "total_credits_usd": credits_info["total_credits"],
                "total_usage_usd": credits_info["total_usage"],
            }
        )

    @app.post("/api/scan-srt")
    def scan_srt() -> Response:
        """Validate a local .srt file path and return its filename and cue count."""
        payload = _parse_json_object()
        srt_path = validate_srt_path(payload.get("file_path"))
        _, cue_count = read_srt_file(srt_path, max_bytes=cfg.max_srt_file_bytes)
        return jsonify(
            {
                "file_name": srt_path.name,
                "cue_count": cue_count,
            }
        )

    @app.post("/api/translate")
    def translate_srt() -> Response:
        """Extract the selected track, translate via OpenRouter, and return UTF-8 .srt."""
        payload = _parse_json_object()
        raw_path = payload.get("file_path")
        extracted = subtitle_service.extract_track_as_srt(
            raw_path,
            payload.get("track_number"),
        )
        translated = translation_service.translate_srt(
            extracted.srt_content,
            target_language=payload.get("target_language") or "si",
            model=payload.get("model"),
        )
        mkv_path = Path(normalize_user_path(raw_path))
        filename = build_srt_filename(
            mkv_path=mkv_path,
            language=translated.target_language_code,
            track_number=extracted.track.track_number,
            include_track_number=False,
            max_stem_length=cfg.max_filename_stem_length,
        )
        return _build_translated_srt_response(translated, filename)

    @app.post("/api/translate-srt")
    def translate_direct_srt() -> Response:
        """Read a local .srt file directly, translate via OpenRouter, and return UTF-8 .srt."""
        payload = _parse_json_object()
        raw_path = payload.get("file_path")
        srt_path = validate_srt_path(raw_path)
        srt_content, _ = read_srt_file(srt_path, max_bytes=cfg.max_srt_file_bytes)
        translated = translation_service.translate_srt(
            srt_content,
            target_language=payload.get("target_language") or "si",
            model=payload.get("model"),
        )
        filename = build_srt_filename(
            mkv_path=srt_path,
            language=translated.target_language_code,
            track_number=1,
            include_track_number=False,
            max_stem_length=cfg.max_filename_stem_length,
        )
        return _build_translated_srt_response(translated, filename)

    @app.errorhandler(SubtitleAppError)
    def handle_app_error(exc: SubtitleAppError) -> tuple[Response, int]:
        """Return safe, clear JSON error messages for expected application errors."""
        logger.info("Handled %s (%d): %s", exc.error_code, exc.status_code, exc.user_message)
        return jsonify({"error": exc.user_message, "code": exc.error_code}), exc.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(exc: HTTPException) -> tuple[Response, int]:
        """Handle standard HTTP errors cleanly for API and browser clients."""
        status_code = exc.code or 500
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "error": exc.description or "Request error.",
                        "code": "http_error",
                    }
                ),
                status_code,
            )
        return Response(
            exc.description or "Request error.",
            status=status_code,
            mimetype="text/plain; charset=utf-8",
        ), status_code

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception) -> tuple[Response, int]:
        """Log full details for unexpected failures and show a safe generic message."""
        logger.exception("Unhandled error while processing %s: %s", request.path, exc)
        return (
            jsonify(
                {
                    "error": "An unexpected error occurred. Details were saved to the application log.",
                    "code": "internal_error",
                }
            ),
            500,
        )

    return app


if __name__ == "__main__":
    import flask.cli

    flask.cli.show_server_banner = lambda *_args, **_kwargs: None
    application = create_app()
    app_cfg: AppConfig = application.config["APP_CONFIG"]
    logger.info("Starting SubKit at http://%s:%d", app_cfg.host, app_cfg.port)
    try:
        application.run(
            host=app_cfg.host,
            port=app_cfg.port,
            debug=app_cfg.debug,
            threaded=True,
        )
    except OSError as exc:
        logger.error("Failed to bind http://%s:%d: %s", app_cfg.host, app_cfg.port, exc)
        print(
            f"\n[ERROR] Could not start SubKit on http://{app_cfg.host}:{app_cfg.port} ({exc}).\n"
            f"Port {app_cfg.port} may already be in use. Set MKV_EXTRACTOR_PORT=5001 and try again.\n",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc
