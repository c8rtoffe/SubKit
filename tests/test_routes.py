"""Flask route, error handling, and security tests using Flask's test client."""

from pathlib import Path
from flask import Flask
from flask.testing import FlaskClient
import pytest

from config import AppConfig


def _make_dummy_mkv(tmp_path: Path, name: str = "Film.mkv") -> Path:
    """Create a dummy file with valid EBML magic bytes."""
    path = tmp_path / name
    path.write_bytes(b"\x1a\x45\xdf\xa3" + b"\x00" * 32)
    return path


def test_index_route_renders_and_sets_security_headers(client: FlaskClient) -> None:
    """GET / serves HTML with strict defensive security headers."""
    response = client.get("/")
    assert response.status_code == 200
    assert b"SubKit" in response.data
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "script-src 'self'" in response.headers["Content-Security-Policy"]


def test_scan_and_extract_success_routes(
    client: FlaskClient, sample_mkv_path: Path
) -> None:
    """POST /api/scan and POST /api/extract succeed end-to-end with UTF-8 SRT download."""
    scan_res = client.post("/api/scan", json={"file_path": f'"{sample_mkv_path}"'})
    assert scan_res.status_code == 200
    scan_data = scan_res.get_json()
    assert scan_data["file_name"] == "Sample Movie.mkv"
    assert scan_data["total_count"] == 1
    assert scan_data["supported_count"] == 1
    assert scan_data["tracks"][0]["track_number"] == 1

    extract_res = client.post(
        "/api/extract",
        json={"file_path": str(sample_mkv_path), "track_number": 1},
    )
    assert extract_res.status_code == 200
    assert extract_res.mimetype == "text/plain"
    assert "utf-8" in extract_res.content_type.lower()
    assert 'filename="Sample Movie.si.srt"' in extract_res.headers["Content-Disposition"]
    assert extract_res.headers["X-Subtitle-Entries"] == "1"
    srt_text = extract_res.data.decode("utf-8")
    assert "ආයුබෝවන්" in srt_text


@pytest.mark.parametrize(
    ("payload", "expected_status", "expected_code"),
    [
        ({"file_path": ""}, 400, "validation_error"),
        ({"file_path": "   "}, 400, "validation_error"),
        ({}, 400, "validation_error"),
    ],
)
def test_scan_empty_or_missing_path_errors(
    client: FlaskClient,
    payload: dict[str, object],
    expected_status: int,
    expected_code: str,
) -> None:
    """Empty or missing path inputs return 400 validation_error."""
    res = client.post("/api/scan", json=payload)
    assert res.status_code == expected_status
    assert res.get_json()["code"] == expected_code


def test_scan_file_not_found_folder_and_wrong_extension(
    client: FlaskClient, tmp_path: Path
) -> None:
    """Missing file, directory path, and non-.mkv file return clear error responses."""
    res_missing = client.post(
        "/api/scan", json={"file_path": str(tmp_path / "does_not_exist.mkv")}
    )
    assert res_missing.status_code == 404
    assert res_missing.get_json()["code"] == "file_not_found"

    folder = tmp_path / "folder.mkv"
    folder.mkdir()
    res_folder = client.post("/api/scan", json={"file_path": str(folder)})
    assert res_folder.status_code == 400
    assert "folder" in res_folder.get_json()["error"].lower()

    mp4 = tmp_path / "clip.mp4"
    mp4.write_bytes(b"1234")
    res_ext = client.post("/api/scan", json={"file_path": str(mp4)})
    assert res_ext.status_code == 400
    assert ".mkv" in res_ext.get_json()["error"]


def test_scan_locked_file_error(
    client: FlaskClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Locked or permission-denied files return 403 file_access_denied."""
    mkv = _make_dummy_mkv(tmp_path)

    def raise_permission(*_args: object, **_kwargs: object) -> object:
        raise PermissionError("Access denied")

    monkeypatch.setattr("builtins.open", raise_permission)
    res = client.post("/api/scan", json={"file_path": str(mkv)})
    assert res.status_code == 403
    assert res.get_json()["code"] == "file_access_denied"


def test_scan_corrupted_and_no_subtitles_errors(
    client: FlaskClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Corrupted MKV files return 422 and files without subtitle tracks return 404."""
    corrupt = tmp_path / "corrupt.mkv"
    corrupt.write_bytes(b"corrupt")
    res_corrupt = client.post("/api/scan", json={"file_path": str(corrupt)})
    assert res_corrupt.status_code == 422
    assert res_corrupt.get_json()["code"] == "corrupted_mkv"

    valid = _make_dummy_mkv(tmp_path)
    monkeypatch.setattr("services.subtitle_service.extract_subtitle_tracks", lambda _p: [])
    res_none = client.post("/api/scan", json={"file_path": str(valid)})
    assert res_none.status_code == 404
    assert res_none.get_json()["code"] == "no_subtitle_tracks"


def test_extract_track_not_found_unsupported_codecs_and_zero_entries(
    client: FlaskClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing track, PGS/VobSub tracks, and zero extracted entries return clear errors."""
    mkv = _make_dummy_mkv(tmp_path)
    monkeypatch.setattr(
        "services.subtitle_service.extract_subtitle_tracks",
        lambda _p: [
            {"type": 0x11, "track_number": 1, "codec_id": "S_TEXT/UTF8", "language": "en", "name": ""},
            {"type": 0x11, "track_number": 2, "codec_id": "S_HDMV/PGS", "language": "en", "name": ""},
            {"type": 0x11, "track_number": 3, "codec_id": "S_VOBSUB", "language": "ja", "name": ""},
        ],
    )

    res_missing_track = client.post(
        "/api/extract", json={"file_path": str(mkv), "track_number": 99}
    )
    assert res_missing_track.status_code == 404
    assert res_missing_track.get_json()["code"] == "track_not_found"

    res_pgs = client.post(
        "/api/extract", json={"file_path": str(mkv), "track_number": 2}
    )
    assert res_pgs.status_code == 422
    assert res_pgs.get_json()["code"] == "unsupported_codec"

    res_vobsub = client.post(
        "/api/extract", json={"file_path": str(mkv), "track_number": 3}
    )
    assert res_vobsub.status_code == 422
    assert res_vobsub.get_json()["code"] == "unsupported_codec"

    monkeypatch.setattr("services.subtitle_service.extract_subtitles", lambda _p, _t: [])
    res_empty = client.post(
        "/api/extract", json={"file_path": str(mkv), "track_number": 1}
    )
    assert res_empty.status_code == 422
    assert res_empty.get_json()["code"] == "empty_subtitles"


def test_unexpected_exception_logs_details_and_returns_generic_message(
    flask_app: Flask,
    app_config: AppConfig,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unexpected server exceptions are logged in full to app.log without leaking details."""
    flask_app.config["TESTING"] = False
    flask_app.config["PROPAGATE_EXCEPTIONS"] = False
    test_client = flask_app.test_client()

    def boom(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError("SECRET_INTERNAL_TRACE_TOKEN")

    monkeypatch.setattr(
        "services.subtitle_service.SubtitleService.scan_tracks",
        boom,
    )

    res = test_client.post("/api/scan", json={"file_path": "C:\\dummy.mkv"})
    assert res.status_code == 500
    body = res.get_json()
    assert body["code"] == "internal_error"
    assert "SECRET_INTERNAL_TRACE_TOKEN" not in body["error"]

    log_text = app_config.log_file.read_text(encoding="utf-8")
    assert "SECRET_INTERNAL_TRACE_TOKEN" in log_text


def test_file_log_strips_ansi_escape_codes(
    flask_app: Flask, app_config: AppConfig
) -> None:
    """ANSI color sequences (e.g. from Werkzeug) are stripped from app.log."""
    import logging

    werkzeug_logger = logging.getLogger("werkzeug")
    werkzeug_logger.info('\x1b[36mGET /static/app.js HTTP/1.1\x1b[0m')

    log_text = app_config.log_file.read_text(encoding="utf-8")
    assert "GET /static/app.js HTTP/1.1" in log_text
    assert "\x1b[" not in log_text


def test_security_rejects_disallowed_host_origin_fetch_site_and_non_json(
    client: FlaskClient,
) -> None:
    """Non-localhost Host, foreign Origin, cross-site Sec-Fetch-Site, and non-JSON are blocked."""
    res_bad_host = client.get("/", headers={"Host": "evil.example.com:5000"})
    assert res_bad_host.status_code == 403

    res_bad_origin = client.post(
        "/api/scan",
        json={"file_path": "C:\\test.mkv"},
        headers={"Origin": "https://evil.example.com"},
    )
    assert res_bad_origin.status_code == 403

    res_cross_site = client.post(
        "/api/scan",
        json={"file_path": "C:\\test.mkv"},
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert res_cross_site.status_code == 403

    res_bad_referer = client.post(
        "/api/scan",
        json={"file_path": "C:\\test.mkv"},
        headers={"Referer": "https://evil.example.com/attack.html"},
    )
    assert res_bad_referer.status_code == 403

    res_browse_cross_origin = client.post(
        "/api/browse",
        headers={"Origin": "https://evil.example.com"},
    )
    assert res_browse_cross_origin.status_code == 403


def test_browse_route_selected_and_cancelled(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """POST /api/browse returns selected path or cancelled=True when dismissed."""
    monkeypatch.setattr("app.pick_mkv_file", lambda: "D:\\Movies\\Sample.mkv")
    res_ok = client.post("/api/browse")
    assert res_ok.status_code == 200
    assert res_ok.get_json() == {
        "file_path": "D:\\Movies\\Sample.mkv",
        "cancelled": False,
    }

    monkeypatch.setattr("app.pick_mkv_file", lambda: None)
    res_cancel = client.post("/api/browse")
    assert res_cancel.status_code == 200
    assert res_cancel.get_json() == {
        "file_path": None,
        "cancelled": True,
    }


def test_translate_config_route_hides_secret_and_reports_availability(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET /api/translate/config reports key status without exposing the key itself."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    res_missing = client.get("/api/translate/config")
    assert res_missing.status_code == 200
    assert res_missing.get_json()["api_key_configured"] is False

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret-value")
    res_present = client.get("/api/translate/config")
    assert res_present.status_code == 200
    body = res_present.get_json()
    assert body["api_key_configured"] is True
    assert "sk-or-secret-value" not in str(body)


def test_translate_route_returns_srt_with_token_and_cost_headers(
    client: FlaskClient, sample_mkv_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """POST /api/translate extracts, translates via OpenRouter, and sets usage headers."""
    from services.translation_service import TranslationResult, TranslationUsage

    def fake_translate(
        _self: object,
        srt_text: str,
        *,
        target_language: object,
        model: object = None,
    ) -> TranslationResult:
        assert "00:00:01,000 --> 00:00:03,500" in srt_text
        return TranslationResult(
            translated_srt="1\n00:00:01,000 --> 00:00:03,500\nHello\nWelcome\n\n",
            cue_count=1,
            model=str(model or "google/gemini-2.5-flash"),
            target_language_code="en",
            target_language_name="English",
            usage=TranslationUsage(
                prompt_tokens=30,
                completion_tokens=15,
                total_tokens=45,
                cost_usd=0.000123,
            ),
        )

    monkeypatch.setattr(
        "services.translation_service.OpenRouterTranslationService.translate_srt",
        fake_translate,
    )

    res = client.post(
        "/api/translate",
        json={
            "file_path": str(sample_mkv_path),
            "track_number": 1,
            "target_language": "en",
            "model": "google/gemini-2.5-flash",
        },
    )
    assert res.status_code == 200
    assert 'filename="Sample Movie.en.srt"' in res.headers["Content-Disposition"]
    assert res.headers["X-Subtitle-Entries"] == "1"
    assert res.headers["X-Translation-Model"] == "google/gemini-2.5-flash"
    assert res.headers["X-Tokens-Prompt"] == "30"
    assert res.headers["X-Tokens-Completion"] == "15"
    assert res.headers["X-Tokens-Total"] == "45"
    assert res.headers["X-Translation-Cost-USD"] == "0.000123"
    assert "Hello\nWelcome" in res.data.decode("utf-8")


def test_translate_route_without_api_key_returns_clear_error(
    client: FlaskClient, sample_mkv_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """POST /api/translate without OPENROUTER_API_KEY returns 400 missing_api_key."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    res = client.post(
        "/api/translate",
        json={
            "file_path": str(sample_mkv_path),
            "track_number": 1,
            "target_language": "si",
            "model": "google/gemini-2.5-flash",
        },
    )
    assert res.status_code == 400
    assert res.get_json()["code"] == "missing_api_key"


def test_save_and_delete_api_key_routes_never_echo_secret(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """POST/DELETE /api/translate/api-key store/clear securely without returning the key."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    secret = "sk-or-v1-super-secret-value-999"

    res_save = client.post("/api/translate/api-key", json={"api_key": secret})
    assert res_save.status_code == 200
    save_json = res_save.get_json()
    assert save_json == {"api_key_configured": True, "api_key_source": "saved"}
    assert secret not in str(save_json)

    res_cfg = client.get("/api/translate/config")
    assert res_cfg.status_code == 200
    assert res_cfg.get_json()["api_key_configured"] is True
    assert res_cfg.get_json()["api_key_source"] == "saved"
    assert secret not in str(res_cfg.get_json())

    res_del = client.delete("/api/translate/api-key")
    assert res_del.status_code == 200
    assert res_del.get_json() == {"api_key_configured": False, "api_key_source": "none"}

    res_bad_origin = client.post(
        "/api/translate/api-key",
        json={"api_key": secret},
        headers={"Origin": "https://evil.example.com"},
    )
    assert res_bad_origin.status_code == 403


def test_direct_srt_scan_and_translate_routes(
    client: FlaskClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """POST /api/scan-srt and POST /api/translate-srt handle .srt files directly."""
    from services.translation_service import TranslationResult, TranslationUsage

    srt_file = tmp_path / "English Movie.srt"
    srt_file.write_text(
        "1\n00:00:01,000 --> 00:00:03,000\nHello there\n\n",
        encoding="utf-8",
    )

    res_scan = client.post("/api/scan-srt", json={"file_path": str(srt_file)})
    assert res_scan.status_code == 200
    assert res_scan.get_json() == {
        "file_name": "English Movie.srt",
        "cue_count": 1,
    }

    bad_ext = tmp_path / "not_srt.txt"
    bad_ext.write_text("hi", encoding="utf-8")
    res_bad = client.post("/api/scan-srt", json={"file_path": str(bad_ext)})
    assert res_bad.status_code == 400

    def fake_translate(
        _self: object,
        srt_text: str,
        *,
        target_language: object = "si",
        model: object = None,
    ) -> TranslationResult:
        assert "Hello there" in srt_text
        return TranslationResult(
            translated_srt="1\n00:00:01,000 --> 00:00:03,000\nආයුබෝවන්\n\n",
            cue_count=1,
            model=str(model or "deepseek/deepseek-v4.1-flash"),
            target_language_code="si",
            target_language_name="Sinhala",
            usage=TranslationUsage(
                prompt_tokens=15,
                completion_tokens=8,
                total_tokens=23,
                cost_usd=0.000010,
            ),
        )

    monkeypatch.setattr(
        "services.translation_service.OpenRouterTranslationService.translate_srt",
        fake_translate,
    )

    res_trans = client.post(
        "/api/translate-srt",
        json={
            "file_path": str(srt_file),
            "target_language": "si",
            "model": "deepseek/deepseek-v4.1-flash",
        },
    )
    assert res_trans.status_code == 200
    assert 'filename="English Movie.si.srt"' in res_trans.headers["Content-Disposition"]
    assert res_trans.headers["X-Subtitle-Entries"] == "1"
    assert res_trans.headers["X-Tokens-Total"] == "23"
    assert res_trans.headers["X-Translation-Cost-USD"] == "0.000010"
    assert "ආයුබෝවන්" in res_trans.data.decode("utf-8")


def test_translate_credits_route_returns_remaining_balance(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET /api/translate/credits returns remaining USD balance when available."""
    monkeypatch.setattr("app.fetch_openrouter_credits", lambda _cfg: None)
    res_none = client.get("/api/translate/credits")
    assert res_none.status_code == 200
    assert res_none.get_json() == {"available": False, "remaining_usd": None}

    monkeypatch.setattr(
        "app.fetch_openrouter_credits",
        lambda _cfg: {"total_credits": 5.0, "total_usage": 0.25, "remaining_credits": 4.75},
    )
    res_ok = client.get("/api/translate/credits")
    assert res_ok.status_code == 200
    assert res_ok.get_json()["available"] is True
    assert res_ok.get_json()["remaining_usd"] == pytest.approx(4.75)

    res_same_origin = client.post(
        "/api/scan",
        data="file_path=test",
        content_type="application/x-www-form-urlencoded",
        headers={"Origin": "http://127.0.0.1:5000"},
    )
    assert res_same_origin.status_code == 400
    assert res_same_origin.get_json()["code"] == "validation_error"


def test_load_config_honors_documented_env_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """config.load_config honors port, model, batch size, timeout, and max SRT bytes env vars."""
    from config import load_config

    monkeypatch.setenv("MKV_EXTRACTOR_PORT", "5055")
    monkeypatch.setenv("DEFAULT_TRANSLATION_MODEL", "google/gemini-2.5-flash")
    monkeypatch.setenv("DEFAULT_TRANSLATION_BATCH_SIZE", "25")
    monkeypatch.setenv("DEFAULT_OPENROUTER_TIMEOUT_SECONDS", "120")
    monkeypatch.setenv("MAX_SRT_FILE_BYTES", "2097152")

    cfg = load_config()
    assert cfg.port == 5055
    assert cfg.default_translation_model == "google/gemini-2.5-flash"
    assert cfg.translation_batch_size == 25
    assert cfg.openrouter_timeout_seconds == 120
    assert cfg.max_srt_file_bytes == 2097152
