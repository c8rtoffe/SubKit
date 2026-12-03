"""Custom application error hierarchy with safe user-facing messages."""


class SubtitleAppError(Exception):
    """Base exception for expected, user-reportable application errors."""

    default_status_code: int = 400
    default_error_code: str = "app_error"

    def __init__(
        self,
        user_message: str,
        status_code: int | None = None,
        error_code: str | None = None,
    ) -> None:
        super().__init__(user_message)
        self.user_message = user_message
        self.status_code = (
            status_code if status_code is not None else self.default_status_code
        )
        self.error_code = (
            error_code if error_code is not None else self.default_error_code
        )


class ValidationError(SubtitleAppError):
    """Raised when user input (path, track number, JSON payload) is invalid."""

    default_status_code = 400
    default_error_code = "validation_error"


class FileNotFoundAppError(SubtitleAppError):
    """Raised when the specified .mkv file does not exist."""

    default_status_code = 404
    default_error_code = "file_not_found"


class FileAccessError(SubtitleAppError):
    """Raised when the .mkv file cannot be opened due to locks or permissions."""

    default_status_code = 403
    default_error_code = "file_access_denied"


class CorruptedMkvError(SubtitleAppError):
    """Raised when the .mkv file is malformed, truncated, or unreadable."""

    default_status_code = 422
    default_error_code = "corrupted_mkv"


class NoSubtitleTracksError(SubtitleAppError):
    """Raised when the .mkv file contains zero subtitle tracks."""

    default_status_code = 404
    default_error_code = "no_subtitle_tracks"


class TrackNotFoundError(SubtitleAppError):
    """Raised when the requested subtitle track number is not in the file."""

    default_status_code = 404
    default_error_code = "track_not_found"


class UnsupportedCodecError(SubtitleAppError):
    """Raised when a subtitle track uses an unsupported or image-based codec."""

    default_status_code = 422
    default_error_code = "unsupported_codec"


class EmptySubtitlesError(SubtitleAppError):
    """Raised when subtitle extraction produces zero non-empty cues."""

    default_status_code = 422
    default_error_code = "empty_subtitles"


class ConfigurationError(SubtitleAppError):
    """Raised when a required server environment setting (e.g., API key) is missing."""

    default_status_code = 400
    default_error_code = "missing_api_key"


class TranslationError(SubtitleAppError):
    """Raised when subtitle translation via OpenRouter fails."""

    default_status_code = 502
    default_error_code = "translation_error"
