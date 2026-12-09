<img src="static/banner.jpg" alt="SubKit" width="100%" />

<img src="static/banner.jpg" alt="SubKit" width="100%" />

# SubKit

Extract `.mkv` subtitle tracks and translate `.srt` files via OpenRouter—local-first, zero-copy, and zero external binaries.

[Quick Start](#quick-start) · [Features](#features) · [AI Translation](#ai-translation) · [Formats](#supported-formats) · [Security](#security) · [Details](#technical-details)

---

## Quick Start

> **Requires:** Windows 10/11, macOS, or Linux with **Python 3.10+** on `PATH` ([python.org](https://www.python.org/downloads/)).

### Windows
1. Clone or download this repository.
2. Double-click **`run.bat`** — creates `.venv`, installs dependencies, shows the `Rich` terminal card, and opens `http://127.0.0.1:5000`.

### macOS / Linux
```bash
chmod +x run.sh
./run.sh
```

3. Pick an **`.mkv`** (extract or translate any text track) or **`.srt`** (translate directly).
4. Extracted or translated `.srt` files download directly to your browser's Downloads folder.

Press `Ctrl + C` or close the terminal window to stop.

---

## Features

- **Zero-Copy Disk Read** — Streams Matroska clusters directly via `py_subtitle_extractor`; multi-GB `.mkv` files are never copied or uploaded.
- **No FFmpeg / MKVToolNix** — Pure Python extraction and `ASS`/`SSA` tag cleanup into clean UTF-8 `.srt`.
- **Cross-Platform File Selection** — Uses Windows Explorer (`IFileOpenDialog`), macOS Finder, or Linux `zenity`/`kdialog`/`tkinter`; handles spaces, Windows long paths (`>248` chars), and Unicode filenames.
- **AI Subtitle Translation** — Translates in 40-cue batches via OpenRouter (default `deepseek/deepseek-v4.1-flash`, or choose any OpenRouter model and target language such as Sinhala `.si.srt`).
- **Live Telemetry** — Shows OpenRouter credit balance, token usage, and USD cost per file.
- **Responsive UI** — Adaptive Apple-inspired light/dark glassmorphism for desktop and mobile displays.

---

## AI Translation

1. Get an API key from [openrouter.ai/keys](https://openrouter.ai/keys).
2. Switch to **Translate (OpenRouter)** in the UI, choose your target language and model (or enter any OpenRouter model ID), paste your key (`sk-or-v1-...`), and click **Save Key**.
3. On Windows, keys are encrypted per-user with **Windows DPAPI** at `%LOCALAPPDATA%\SubKit\openrouter.key.dpapi`; on macOS/Linux, stored with `0600` permissions at `~/.config/subkit/openrouter.key` (or set `OPENROUTER_API_KEY`).

---

## Supported Formats

| Codec ID | Format | Status | Output |
| :--- | :--- | :--- | :--- |
| `S_TEXT/UTF8` / `S_TEXT/ASCII` | SubRip (SRT) | Supported | Direct UTF-8 `.srt` |
| `S_TEXT/WEBVTT` | WebVTT | Supported | Converted to `.srt` |
| `S_TEXT/ASS` / `S_ASS` / `S_SSA` | ASS / SSA | Supported | Plain `.srt` (tags stripped) |
| `S_HDMV/PGS`, `S_VOBSUB`, `S_DVBSUB`, `S_IMAGE/BMP` | Image-based | Disabled | Requires OCR |

---

## Security

- **Localhost-Only** — Binds to `127.0.0.1` with strict `Host`, `Origin`, `Referer`, and `Sec-Fetch-Site` checks.
- **Hardened Headers** — `CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`.
- **DPAPI Key Vault** — Keys stay encrypted on your Windows account; never logged, committed, or returned to the browser.

---

## Technical Details

<details>
<summary>Configuration & Environment Variables</summary>

| Variable | Default | Description |
| :--- | :--- | :--- |
| `MKV_EXTRACTOR_PORT` | `5000` | Local server port (`1`–`65535`) |
| `OPENROUTER_API_KEY` | *(DPAPI store)* | Env var alternative to UI key vault |
| `DEFAULT_TRANSLATION_MODEL` | `deepseek/deepseek-v4.1-flash` | Default OpenRouter model |
| `DEFAULT_TRANSLATION_BATCH_SIZE` | `40` | Cues per translation request |
| `DEFAULT_OPENROUTER_TIMEOUT_SECONDS` | `90` | API request timeout |
| `MAX_SRT_FILE_BYTES` | `10485760` (`10 MB`) | Max standalone `.srt` file size in bytes |

</details>

<details>
<summary>Project Structure</summary>

```text
SubKit/
├── app.py                        # Flask server, security guards, routes & logging
├── config.py                     # Immutable configuration & env overrides
├── run.bat                       # Windows one-click launcher
├── run.sh                        # macOS / Linux launcher
├── LICENSE                       # MIT License
├── requirements.txt              # Flask, py_subtitle_extractor, pytest, rich
├── services/
│   ├── subtitle_service.py       # Matroska inspection, ASS cleanup & SRT extraction
│   └── translation_service.py    # Batched OpenRouter translation & cost accounting
├── utils/
│   ├── errors.py                 # Typed error hierarchy & HTTP status mapping
│   ├── file_picker.py            # Native OS file dialog (Windows COM / macOS / Linux)
│   ├── filename_sanitizer.py     # Windows-safe filenames & RFC 5987 headers
│   ├── path_validator.py         # Path normalization, long-path & lock handling
│   ├── secret_store.py           # Windows DPAPI / 0600 POSIX storage for API keys
│   └── terminal_ui.py            # Rich terminal startup card
├── templates/
│   └── index.html                # Single-page responsive UI (light & dark mode)
├── static/
│   ├── app.js                    # Frontend state, track selection & downloads
│   ├── style.css                 # Design tokens & offline fallback styles
│   ├── tailwind-config.js        # Tailwind Play CDN theme
│   ├── banner.jpg                # README hero banner
│   └── favicon.svg               <img src="static/banner.jpg" alt="SubKit" width="100%" />

# SubKit icon
└── tests/                        # Unit & route test suite (pytest)
```

</details>

<details>
<summary>Running Tests & Edge Cases</summary>

```powershell
& ".venv\Scripts\python.exe" -m pytest -v
```

- **Image-based tracks (`PGS`, `VobSub`, `DVB`, `BMP`):** Disabled in UI (requires OCR).
- **Compressed tracks (`ContentEncoding` / zlib):** Raw UTF-8 decoding only; zlib-compressed payloads are unsupported.
- **Matroska `TimecodeScale`:** Assumes standard `1 ms` (`1,000,000 ns`).
- **Unfinalized MKVs:** Streaming-recorded MKVs without segment size may not parse completely.

</details>

---

## License

Released under the [MIT License](LICENSE).
