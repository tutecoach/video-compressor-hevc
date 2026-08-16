# Automated Video Compressor & Real-Time Dashboard (v2.0) 🎬⚡

[![CI](https://github.com/tutecoach/video-compressor-hevc/actions/workflows/ci.yml/badge.svg)](https://github.com/tutecoach/video-compressor-hevc/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-Ready-green.svg)](https://ffmpeg.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](https://github.com/tutecoach/video-compressor-hevc)
[![Code Style](https://img.shields.io/badge/code%20style-pep8-green.svg)](https://www.python.org/dev/peps/pep-0008/)

> 🌐 **[Leer esta documentación en Español](README.es.md)**

A production-grade, local-first video compression suite designed to batch-convert large video libraries to modern **H.265/HEVC** with a **strict 5-step Quality Assurance (QA) verification pipeline**, zero-dependency Python backend, and an interactive real-time web dashboard.

---

## 🌟 Key Highlights

- **Massive Space Savings**: Typically achieves **50% to 75% file size reduction** while retaining high visual fidelity using H.265 Constant Rate Factor (CRF).
- **Bulletproof 5-Step QA Verification**: Every transcoded file undergoes full stream decode verification and duration comparison before any source modification occurs. Zero data corruption risk.
- **Atomic Swap with Fail-Safe Backup**: Replaces originals atomically on the filesystem after safely archiving them into a dedicated `_originals_backup/` directory.
- **Interactive Real-Time Dashboard**: Built with vanilla HTML5/CSS3/JavaScript—displays dynamic encoding FPS, real-time progress bars, speed multipliers, estimated completion time (ETA), storage space metrics, and in-browser video previews.
- **Hardware Acceleration Ready**: Seamless support for software encoding (`libx265`) as well as NVIDIA NVENC (`hevc_nvenc`), Intel QuickSync (`hevc_qsv`), AMD AMF (`hevc_amf`), and Apple VideoToolbox (`hevc_videotoolbox`).
- **Zero Python Dependencies**: Powered entirely by the Python standard library (`http.server`, `subprocess`, `threading`, `json`, `sqlite3`). Requires only the system `ffmpeg`/`ffprobe` binaries.

---

## 🏛️ System Architecture & QA Pipeline

```mermaid
flowchart TD
    subgraph Scanning & Queue
        A[Scan Directory Recursively] --> B[Probe Video Codec & Metadata]
        B --> C{Already HEVC?}
        C -- Yes --> D[Skip File]
        C -- No --> E[Add to Compression Queue]
    end

    subgraph Processing & 5-Step Verification
        E --> F[1. Transcode to .tmp_compress.mp4]
        F --> G{Step 2: FFmpeg Exit Code == 0?}
        G -- No --> ERR[Flag Error & Remove Temp File]
        G -- Yes --> H{Step 3: Full Stream Decode Check\n'ffmpeg -v error -f null -'}
        H -- Corrupted --> ERR
        H -- Passed --> I{Step 4: Duration Match\n'Delta <= 0.5s'}
        I -- Mismatch --> ERR
        I -- Match --> J{Step 5: File Size Reduced?\n'Size_tmp < Size_orig'}
        J -- No Gain --> K[Discard Temp & Preserve Original]
        J -- Smaller --> L[Step 6: Move Original to Backup & Atomic Swap]
    end

    L --> M[Update Dashboard KPIs & State]
```

---

## 🖥️ Real-Time Dashboard Features

- **Storage & Efficiency Metrics**: Total original vs. compressed size, total GB saved, compression ratio.
- **Live Stream Inspector**: Real-time FPS, encoding speed (e.g. `2.4x`), remaining time (ETA), and active resolution.
- **Interactive Queue Management**: Start, pause, resume, or skip files dynamically.
- **Video Preview Player**: Embedded player to instantly verify output quality directly in your browser.

---

## 📦 Prerequisites

1. **Python 3.9+** ([Download Python](https://www.python.org/downloads/))
2. **FFmpeg** (Ensure `ffmpeg` and `ffprobe` are in your system `PATH`):
   - **Windows**: `winget install Gyan.FFmpeg` or download from [gyan.dev](https://www.gyan.dev/ffmpeg/builds/)
   - **macOS**: `brew install ffmpeg`
   - **Linux**: `sudo apt update && sudo apt install ffmpeg`

Verify setup:
```bash
ffmpeg -version
ffprobe -version
```

---

## ⚡ Quickstart

### 1. Clone the Repository
```bash
git clone https://github.com/tutecoach/video-compressor-hevc.git
cd video-compressor-hevc
```

### 2. Launch the Application
```bash
python compressor_app.py --dir "/path/to/your/videos"
```

The application automatically initializes the web dashboard at `http://localhost:8080` and opens your default browser. Click **Iniciar** (Start) whenever you are ready.

---

## 🛠️ CLI Options Reference

| Flag | Default | Description |
|---|---|---|
| `--dir` | *(Required)* | Root directory to recursively scan and process |
| `--port` | `8080` | Port for the local web control panel |
| `--crf` | `24` | Constant Rate Factor (18–28 typical; lower = higher visual quality) |
| `--preset` | `medium` | Encoding speed preset (`ultrafast` to `veryslow`) |
| `--encoder` | `libx265` | Video encoder (`libx265`, `hevc_nvenc`, `hevc_qsv`, `hevc_amf`) |
| `--extensions` | `.mp4,.mov,.mkv,.avi` | Comma-separated video file extensions |
| `--min-size-mb` | `5.0` | Minimum file size threshold to consider for compression |
| `--no-skip-hevc` | `False` | Force re-encoding of files already encoded in HEVC/H.265 |
| `--no-backup` | `False` | Overwrite original files directly without preserving backup |
| `--dry-run` | `False` | Scan and populate queue without modifying or transcoding |
| `--auto-start` | `False` | Automatically start batch queue immediately on startup |
| `--no-browser` | `False` | Do not automatically open default web browser |

### Advanced Example
```bash
python compressor_app.py --dir "D:\Videos" --encoder hevc_nvenc --crf 22 --preset slow --min-size-mb 20
```

---

## 🧪 Automated Testing

Unit tests cover the core logic (progress string parsing, bitrate and ratio calculation, duration tolerance, and safety checks):

```bash
# Using Python standard unittest
python -m unittest test_compressor.py

# Using pytest
pip install pytest
pytest test_compressor.py -v
```

---

## 🤝 Contributing

Contributions are welcome! Please feel free to open an issue or submit a pull request:
1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'feat: add some amazing feature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## 👤 Author

**tutecoach**
- GitHub: [@tutecoach](https://github.com/tutecoach)
- Portfolio / Contact: Open for freelance inquiries, contract work, and engineering roles.

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
