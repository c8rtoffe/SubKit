<h1><img src="static/favicon.svg" alt="SubKit" width="36" height="36" align="absmiddle" />&nbsp; SubKit</h1>

**Extract `.mkv` subtitle tracks and translate `.srt` files into Sinhala.**  
Local-first. Zero-copy disk streaming. No FFmpeg or MKVToolNix required.

<p>
  <a href="#quick-start">Quick Start</a> &nbsp;·&nbsp;
  <a href="#highlights">Highlights</a> &nbsp;·&nbsp;
  <a href="#sinhala-ai-translation">AI Translation</a> &nbsp;·&nbsp;
  <a href="#supported-formats">Formats</a> &nbsp;·&nbsp;
  <a href="#security">Security</a> &nbsp;·&nbsp;
  <a href="#architecture">Architecture</a>
</p>

---

## Highlights

- **Direct Disk Read** — Streams Matroska clusters directly from disk via `py_subtitle_extractor`. Multi-GB `.mkv` files are never copied or uploaded.
- **Zero External Binaries** — Pure Python engine. No FFmpeg or MKVToolNix installation needed.
- **Native Windows Picker** — Opens Windows Explorer directly, supporting spaces, long paths (`>248` chars), and Unicode filenames.
- **Clean UTF-8 `.srt`** — Extracts `SRT` / `WebVTT` tracks and strips Matroska prefixes and `{...}` override tags from `ASS` / `SSA` tracks.
- **Sinhala AI Translation** — Translates `.mkv` subtitle tracks or standalone `.srt` files into natural **Sinhala (`.si.srt`)** via OpenRouter (`deepseek/deepseek-v4.1-flash`).
- **Live Cost & Balance** — Shows your OpenRouter credit balance, token breakdown, and USD cost per file.

---

## Quick Start

> **Requires:** Windows 10 / 11 and **Python 3.10+** on `PATH` ([python.org](https://www.python.org/downloads/)).

1. **Download or clone** this repository.
2. **Double-click `run.bat`** — On first run, it creates `.venv`, installs dependencies, displays the terminal status card, and opens `http://127.0.0.1:5000` in your browser.
3. **Choose an `.mkv` or `.srt` file**:
   - **`.mkv`** — Inspect embedded subtitle tracks, then **Download Original `.srt`** or **Translate (OpenRouter)**.
   - **`.srt`** — Jump straight to **Translate (OpenRouter)** to generate a `.si.srt` file.

Press `Ctrl + C` in the terminal or close the window to stop the server.

---

## Sinhala AI Translation

SubKit translates subtitles in **40-cue batches** while preserving timestamps and cue order.

1. Open the **Translate (OpenRouter)** tab in the web UI.
2. Enter your OpenRouter API key (`sk-or-v1-...`) and click **Save Key**.
3. Your key is encrypted per-user with **Windows DPAPI** and stored locally at:
   ```text
   %LOCALAPPDATA%\SubKit\openrouter.key.dpapi
   ```
   *(Or set the `OPENROUTER_API_KEY` environment variable before running `run.bat`.)*

---

## Supported Formats

| Codec ID | Format | Status | Behavior |
| :--- | :--- | :--- | :--- |
| `S_TEXT/UTF8` | SubRip (UTF-8) | Supported | Direct UTF-8 `.srt` extraction |
| `S_TEXT/ASCII` | SubRip (ASCII) | Supported | Direct UTF-8 `.srt` extraction |
| `S_TEXT/WEBVTT` | WebVTT | Supported | Converted to UTF-8 `.srt` |
| `S_TEXT/ASS` / `S_ASS` | Advanced SubStation Alpha | Supported | Strips prefix fields & `{...}` tags |
| `S_TEXT/SSA` / `S_SSA` | SubStation Alpha | Supported | Strips prefix fields & `{...}` tags |
| `S_HDMV/PGS`, `S_VOBSUB`, `S_DVBSUB`, `S_IMAGE/BMP` | Image-based subtitles | Disabled | Requires OCR |
| `S_HDMV/TEXTST`, `S_KATE`, `S_TEXT/USF` | TextST / Kate / USF | Disabled | Unsupported codecs |

---

## Security

Built strictly for **local desktop use**:

- **Localhost-Only** — Binds to `127.0.0.1` and rejects non-localhost or cross-site `Host`, `Origin`, `Referer`, and `Sec-Fetch-Site` headers.
- **Hardened Headers** — Enforces `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store`.
- **DPAPI Key Vault** — API keys are encrypted for your Windows user account only and are never logged, committed, or sent back to the browser.
- **Path & Log Safety** — Validates `.mkv` / `.srt` paths, sanitizes download filenames for Windows, and strips ANSI sequences from `logs/app.log`.

---

## Configuration

Defaults live in [`config.py`](config.py) and can be overridden with environment variables:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `MKV_EXTRACTOR_PORT` | `5000` | Local Flask server port (`1`–`65535`) |
| `OPENROUTER_API_KEY` | *(DPAPI store)* | Optional env var alternative to the UI key vault |
| `DEFAULT_TRANSLATION_MODEL` | `deepseek/deepseek-v4.1-flash` | Default OpenRouter model |
| `DEFAULT_TRANSLATION_BATCH_SIZE` | `40` | Cues per translation request |
| `DEFAULT_OPENROUTER_TIMEOUT_SECONDS` | `90` | HTTP timeout for OpenRouter calls |
| `MAX_SRT_FILE_BYTES` | `10 MB` | Max standalone `.srt` file size |

---

## Architecture

```text
SubKit/
├── app.py                        # Flask server, security guards, routes & logging
├── config.py                     # Immutable configuration & env overrides
├── run.bat                       # Windows one-click launcher
├── requirements.txt              # Pinned dependencies (Flask, py_subtitle_extractor, pytest, rich)
├── services/
│   ├── subtitle_service.py       # Matroska track inspection, ASS cleanup & SRT extraction
│   └── translation_service.py    # Batched OpenRouter translation & cost accounting
├── utils/
│   ├── errors.py                 # Typed error hierarchy & HTTP status mapping
│   ├── file_picker.py            # Native Windows Explorer file dialog (Tkinter)
│   ├── filename_sanitizer.py     # Windows-safe Unicode filenames & RFC 5987 headers
│   ├── path_validator.py         # Path normalization, long-path (\\?\) & lock handling
│   ├── secret_store.py           # Windows DPAPI encryption for API keys
│   └── terminal_ui.py            # Rich terminal startup card
├── templates/
│   └── index.html                # Single-page glassmorphism UI (light & dark mode)
├── static/
│   ├── app.js                    # Frontend state, track selection & downloads
│   ├── style.css                 # Design tokens & offline fallback styles
│   ├── tailwind-config.js        # Tailwind Play CDN theme
│   └── favicon.svg               # SubKit icon
└── tests/                        # Unit & route test suite (pytest)
```

---

## Running Tests

```powershell
& ".venv\Scripts\python.exe" -m pytest -v
```

```bat
".venv\Scripts\python.exe" -m pytest -v
```

<details>
<summary>Technical Notes & Edge Cases</summary>

- **Image-based subtitles (`PGS`, `VobSub`, `DVB`, `BMP`):** Cannot be extracted as `.srt` without OCR and are disabled in the track list.
- **Compressed subtitle tracks (`ContentEncoding` / zlib):** `py_subtitle_extractor` decodes raw UTF-8 subtitle bytes without decompressing Matroska `ContentCompression` payloads.
- **ASS / SSA styling:** Dialogue text is preserved as plain `.srt`; Matroska prefix fields and `{...}` override tags are stripped.
- **Matroska `TimecodeScale`:** Assumes the standard `1 ms` (`1,000,000 ns`) `TimecodeScale`.
- **Unfinalized MKV files:** Streaming-recorded MKVs with an unknown segment size may not parse completely.

</details>
