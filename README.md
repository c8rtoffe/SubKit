<div align="center">

<img src="static/favicon.svg" alt="SubKit Logo" width="76" height="76" />

# SubKit

**A fast, local-first Windows web app to inspect `.mkv` subtitle tracks, extract clean UTF-8 `.srt` files, and translate subtitles into Sinhala with AI — zero FFmpeg or MKVToolNix required.**

<p>
  <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D4?style=for-the-badge&logo=windows&logoColor=white" alt="Platform: Windows" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Flask-3.1.3-111111?style=for-the-badge&logo=flask&logoColor=white" alt="Flask 3.1.3" />
  <img src="https://img.shields.io/badge/AI%20Translation-OpenRouter-6366F1?style=for-the-badge&logo=openai&logoColor=white" alt="OpenRouter AI Translation" />
  <img src="https://img.shields.io/badge/Tests-57%20Passing-2EA44F?style=for-the-badge&logo=pytest&logoColor=white" alt="Tests Passing" />
</p>

<p>
  <a href="#features">Features</a> •
  <a href="#how-it-works">How It Works</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#ai-sinhala-translation">AI Translation</a> •
  <a href="#supported-subtitle-formats">Supported Formats</a> •
  <a href="#security--privacy">Security</a> •
  <a href="#project-structure">Architecture</a> •
  <a href="#running-tests">Tests</a>
</p>

</div>

---

## Features

| Feature | Description |
| :--- | :--- |
| **Zero-Copy Disk Streaming** | Streams EBML/Matroska clusters directly from disk via `py_subtitle_extractor` — multi-GB `.mkv` files are never copied or uploaded. |
| **No External Binaries** | Pure Python extraction engine with **no FFmpeg or MKVToolNix** installation required. |
| **Native Windows File Picker** | Opens Windows Explorer directly, handling spaces, long paths (`>248` chars), and Unicode filenames (Sinhala, Japanese, etc.). |
| **Clean `.srt` & ASS/SSA Cleanup** | Extracts `SRT` / `WebVTT` tracks and automatically strips Matroska dialogue prefixes and `{...}` override tags from `ASS` / `SSA` tracks into clean UTF-8 `.srt`. |
| **One-Click Sinhala AI Translation** | Translate directly from an `.mkv` subtitle track or an existing `.srt` file into natural **Sinhala (`.si.srt`)** using OpenRouter (`deepseek/deepseek-v4.1-flash`). |
| **Cost & Credit Transparency** | Displays your live OpenRouter balance plus prompt tokens, completion tokens, total tokens, and USD cost after each translation. |
| **Windows DPAPI Key Vault** | Encrypts your OpenRouter API key per-user with Windows **DPAPI** (`CryptProtectData`) — never hardcoded and never sent back to the browser. |

---

## How It Works

```mermaid
flowchart LR
    A["Choose .mkv or .srt<br/>(Windows Explorer)"] --> B{"File Type?"}
    B -- ".mkv" --> C["Scan Subtitle Tracks<br/>(Zero-Copy Stream)"]
    C --> D{"Action Mode"}
    D -- "Download Original" --> E["UTF-8 .srt Download"]
    D -- "Translate (OpenRouter)" --> F["Batched AI Translation<br/>(40 cues / batch)"]
    B -- ".srt (≤ 10 MB)" --> F
    F --> G["Download .si.srt +<br/>Token & Cost Summary"]
```

---

## Quick Start

### Prerequisites
- **Windows 10 / 11**
- **Python 3.10+** installed and added to `PATH` ([python.org/downloads](https://www.python.org/downloads/))

### Launch in One Click

1. Clone or download this repository.
2. Double-click **`run.bat`** in the project folder:
   - On the first run, it automatically creates a `.venv` virtual environment and installs pinned dependencies (`Flask`, `py_subtitle_extractor`, `pytest`, `rich`).
   - Starts the local server at `http://127.0.0.1:5000` and opens your default browser automatically.
3. Click **Choose MKV or SRT File...**:
   - **Pick an `.mkv` file** → Inspect all embedded subtitle tracks, select any supported text track, and choose **Download Original .srt** or **Translate (OpenRouter)**.
   - **Pick an `.srt` file** → Jumps straight into **Translate (OpenRouter)** so you can generate a Sinhala `.si.srt` file in one click.

> [!TIP]
> To stop the server at any time, press `Ctrl + C` in the terminal window or simply close the window.

---

## AI Sinhala Translation

SubKit integrates with **OpenRouter** (defaulting to `deepseek/deepseek-v4.1-flash`) to translate extracted or standalone `.srt` subtitles into **Sinhala (`.si.srt`)** in 40-cue batches while preserving timestamps and cue order.

### Setting Up Your API Key
1. Open the **Translate (OpenRouter)** tab in the web UI.
2. Paste your OpenRouter API key (`sk-or-v1-...`) and click **Save Key**.
3. Your key is encrypted via **Windows DPAPI** and stored locally at:
   ```text
   %LOCALAPPDATA%\SubKit\openrouter.key.dpapi
   ```
   *(Alternatively, you can set the `OPENROUTER_API_KEY` environment variable before launching `run.bat`.)*

### What You Get After Translation
- Clean UTF-8 **`.si.srt`** download ready for VLC, MPV, Plex, or Jellyfin.
- Live **OpenRouter credit balance** indicator.
- Per-file usage telemetry card showing **Prompt Tokens**, **Output Tokens**, **Total Tokens**, and **File Cost (USD)**.

---

## Supported Subtitle Formats

SubKit automatically inspects every subtitle track in your `.mkv` file, labels its Matroska `CodecID`, and clearly flags unsupported image-based formats.

| Matroska `CodecID` | Format | Status | Behavior |
| :--- | :--- | :---: | :--- |
| `S_TEXT/UTF8` | SubRip (SRT / UTF-8) | ✅ Supported | Direct UTF-8 `.srt` extraction |
| `S_TEXT/ASCII` | SubRip (SRT / ASCII) | ✅ Supported | Direct UTF-8 `.srt` extraction |
| `S_TEXT/WEBVTT` | WebVTT (Text) | ✅ Supported | Converted to UTF-8 `.srt` |
| `S_TEXT/ASS` / `S_ASS` | Advanced SubStation Alpha | ✅ Supported | Strips prefix fields & `{...}` tags to plain `.srt` |
| `S_TEXT/SSA` / `S_SSA` | SubStation Alpha | ✅ Supported | Strips prefix fields & `{...}` tags to plain `.srt` |
| `S_HDMV/PGS` | Blu-ray PGS (Image) | ❌ Disabled | Image-based; requires OCR |
| `S_VOBSUB` | DVD VobSub (Image) | ❌ Disabled | Image-based; requires OCR |
| `S_DVBSUB` | DVB Subtitles (Image) | ❌ Disabled | Image-based; requires OCR |
| `S_IMAGE/BMP` | Bitmap Image Subtitles | ❌ Disabled | Image-based; requires OCR |
| `S_HDMV/TEXTST` / `S_KATE` / `S_TEXT/USF` | TextST / Ogg Kate / USF XML | ❌ Disabled | Unsupported subtitle codecs |

---

## Security & Privacy

SubKit is built strictly for **local desktop use** with defensive guards enabled by default:

- **Localhost-Only Binding & Host Filtering** — Binds to `127.0.0.1` and rejects requests whose `Host`, `Origin`, `Referer`, or `Sec-Fetch-Site` headers indicate non-localhost or cross-site access.
- **Hardened HTTP Headers** — Applies `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store` on dynamic/API responses.
- **DPAPI Secret Storage** — API keys are encrypted for the current Windows user account only and are never logged, committed, or returned to client JavaScript.
- **Path & Filename Sanitization** — Validates `.mkv` / `.srt` paths, enforces Windows reserved-name/character sanitization on download filenames, and scrubs ANSI escape sequences from rotating logs (`logs/app.log`).

---

## Configuration

Default settings live in [`config.py`](config.py) and can be customized via environment variables where supported:

| Setting / Env Var | Default | Description |
| :--- | :--- | :--- |
| `MKV_EXTRACTOR_PORT` | `5000` | Override the local Flask server port (`1`–`65535`). |
| `OPENROUTER_API_KEY` | *(DPAPI store)* | Optional environment variable alternative to saving the key in the UI. |
| `DEFAULT_TRANSLATION_MODEL` | `deepseek/deepseek-v4.1-flash` | Default OpenRouter model used for Sinhala translation. |
| `DEFAULT_TRANSLATION_BATCH_SIZE` | `40` | Number of subtitle cues sent per OpenRouter request. |
| `DEFAULT_OPENROUTER_TIMEOUT_SECONDS` | `90` | HTTP request timeout for translation API calls. |
| `MAX_SRT_FILE_BYTES` | `10 MB` | Maximum standalone `.srt` file size accepted for direct translation. |

---

## Project Structure

```text
SubKit/
├── app.py                        # Flask entry point, localhost security guards, HTTP routes & logging
├── config.py                     # Centralized immutable configuration & env overrides
├── run.bat                       # Windows one-click launcher (.venv setup + browser launch)
├── requirements.txt              # Pinned dependencies (Flask, py_subtitle_extractor, pytest, rich)
├── services/
│   ├── subtitle_service.py       # Matroska track inspection, ASS cleanup & SRT extraction
│   └── translation_service.py    # Batched OpenRouter SRT translation, credit & cost accounting
├── utils/
│   ├── errors.py                 # Typed application error hierarchy & HTTP status mapping
│   ├── file_picker.py            # Thread-safe native Windows Explorer file dialog (Tkinter)
│   ├── filename_sanitizer.py     # Windows-safe Unicode filenames & RFC 5987 Content-Disposition
│   ├── path_validator.py         # Path normalization, long-path (\\?\) & Windows lock error handling
│   ├── secret_store.py           # Windows DPAPI encryption/decryption for OpenRouter API keys
│   └── terminal_ui.py            # Rich-powered terminal startup banner matching the web theme
├── templates/
│   └── index.html                # Single-page glassmorphism Bento UI (light & dark mode)
├── static/
│   ├── app.js                    # Vanilla JS frontend state, track selection & download handling
│   ├── style.css                 # Custom design tokens & fallback styling
│   ├── tailwind-config.js        # Tailwind Play CDN theme configuration
│   └── favicon.svg               # SubKit SVG icon
└── tests/                        # Unit and Flask route test suite (pytest)
```

---

## Running Tests

Run the full test suite from the project root:

**PowerShell:**
```powershell
& ".venv\Scripts\python.exe" -m pytest -v
```

**Command Prompt:**
```bat
".venv\Scripts\python.exe" -m pytest -v
```

> [!NOTE]
> On Windows systems where standalone `pip.exe` or `pytest.exe` is restricted by Application Control policies, always invoke modules through `.venv\Scripts\python.exe -m ...` (just as `run.bat` does).

---

## Known Limitations

<details>
<summary>Click to view technical notes & edge cases</summary>

- **Image-based subtitles (`PGS`, `VobSub`, `DVB`, `BMP`):** Picture-based tracks cannot be extracted as `.srt` without OCR and are automatically disabled in the track list.
- **Compressed subtitle tracks (`ContentEncoding` / zlib):** `py_subtitle_extractor` decodes raw subtitle block bytes as UTF-8 without decompressing Matroska `ContentCompression` payloads. Tracks using header/zlib compression may fail or produce garbled output.
- **ASS / SSA styling:** Dialogue text is preserved as clean plain `.srt`, while Matroska prefix fields and `{...}` override tags (positioning, colors, karaoke) are stripped.
- **Matroska `TimecodeScale`:** Assumes Matroska's standard `1 ms` (`1,000,000 ns`) `TimecodeScale`. Files authored with a non-standard `TimecodeScale` will have scaled timestamps.
- **Live / unfinalized MKV files:** Streaming-recorded MKVs with an unknown/unfinalized EBML segment size may not parse completely.
- **Multi-GB files on slow drives:** Extraction streams sequentially without loading the video into memory, though scanning a very large MKV on an HDD or network drive still takes a few seconds of disk I/O.

</details>
