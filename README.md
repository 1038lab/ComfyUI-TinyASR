<div align="center">

# **ComfyUI-TinyASR**

<p>
  <a href="https://github.com/1038lab/ComfyUI-TinyASR/stargazers"><img src="https://img.shields.io/github/stars/1038lab/ComfyUI-TinyASR?style=flat&logo=github&color=181717" alt="GitHub Stars" /></a>
  <a href="https://huggingface.co/1038lab/TinyASR"><img src="https://img.shields.io/badge/Hugging%20Face-1038lab%2FTinyASR-FFD21E?style=flat&logo=huggingface&logoColor=FFD21E" alt="Hugging Face" /></a>
  <a href="https://www.youtube.com/@Ai-Lab-1038"><img src="https://img.shields.io/badge/YouTube-%40Ai--Lab--1038-FF0000?style=flat&logo=youtube&logoColor=white" alt="YouTube" /></a>
  <a href="https://x.com/1038lab"><img src="https://img.shields.io/badge/-%401038lab-181717?style=flat&logo=x&logoColor=white" alt="X" /></a>
  <a href="https://github.com/1038lab/ComfyUI-TinyASR/blob/main/LICENSE"><img src="https://img.shields.io/github/license/1038lab/ComfyUI-TinyASR?style=flat&color=blue" alt="License" /></a>
</p>

**English** | [中文](README_zh.md)

</div>

**ComfyUI-TinyASR** is an ultra-lightweight, CPU-only speech-to-text and subtitle node pack for ComfyUI. Instead of bundling a multi-gigabyte multilingual checkpoint, it splits each language into its own **30–40 MB standalone pack** that downloads only when needed — and transcribes **in seconds even on CPU** (~5–10× faster than realtime, e.g. ~2 seconds for an 11-second clip) with **0 GPU VRAM**.

Connect any `AUDIO` input (`RecordAudio`, `LoadAudio`, or TTS/video audio), and the node automatically converts it to 16 kHz mono, detects the spoken language, and outputs clean text or timestamped SRT/TXT subtitles.

![ComfyUI-TinyASR](https://github.com/user-attachments/assets/1e63f169-8488-423c-9527-d35062cd8e67)

## News & Updates

- **2026/12/31**: Update ComfyUI-TinyASR to **v1.0.1** ( [update.md](update.md#v101-20261231) ) — Added 7-language ComfyUI UI localization, automatic re-download for corrupted model files, and a multi-clip batch audio warning.
- **2026/12/30**: Update ComfyUI-TinyASR to **v1.0.0** ( [update.md](update.md#v100-20261230) ) — Initial release with `ASR (TinyASR)` and `Subtitle (TinyASR)` nodes.

## What You Can Accomplish

| Task / Goal | How to Wire It | Notes |
|---|---|---|
| **Voice recording to text** | `RecordAudio` → `ASR (TinyASR)` → `PreviewAny` / Prompt | Record with your microphone, transcribe on demand, and feed `TEXT` into downstream nodes with 0 VRAM overhead. |
| **Generate SRT / TXT subtitles for audio or video** | `LoadAudio` → `Subtitle (TinyASR)` → `PreviewAny` | Set `output_format` to `srt` or `txt` to save timestamped subtitle files automatically. |
| **Multilingual transcription without pre-downloading GBs** | Leave `language` on `auto` | Detects across 74 spoken languages (94 variants in 38 packs) and downloads only the pack you need. |

## Nodes & Parameters (`🧪AILab/🎙️TinyASR`)

### 1. `ASR (TinyASR)`
Quick speech-to-text transcription.
- **Output**:
  - `TEXT` (`STRING`): Full transcribed text.

| Parameter | Type | Default | Options | What it does |
|---|---|---|---|---|
| `audio` | AUDIO | required | — | Any ComfyUI `AUDIO` input. Resampled and mixed to 16 kHz mono automatically. |
| `language` | COMBO | `auto` | `auto` + 94 variants | `auto` detects the spoken language automatically. Pick a specific language to skip detection and download only that pack. |
| `language_pack` | COMBO | `auto` | `auto` + 38 packs | Leave on `auto` unless a language exists in multiple packs (e.g. `en-ru-uk` vs `en-fa`) and you want to force a specific one. |
| `beam` | INT | `4` | `1–8` | Decoding quality vs. speed. `4` is balanced; `1` is the fastest draft mode. |
| `hints` | STRING | empty | multiline text | Optional names, brands, or terms (comma-separated) to improve spelling accuracy. |
| `unload_models` | BOOLEAN | `true` | `true` / `false` | Frees loaded packs from RAM after each run. Turn off when running multiple clips in a row for faster repeats. |

### 2. `Subtitle (TinyASR)`
Transcription with sentence grouping, timestamps, and optional file export.
- **Outputs**:
  - `TEXT` (`STRING`): Full transcribed text.
  - `SUBTITLES` (`STRING`): Timestamped lines formatted as `start-end: text` (in seconds).
  - `OUTPUT_PATH` (`STRING`): Saved `.srt` or `.txt` file path (empty when `output_format` is `none`).

| Parameter | Type | Default | Options | What it does |
|---|---|---|---|---|
| `audio` | AUDIO | required | — | Audio clip to transcribe into subtitle cues. |
| `language` | COMBO | `auto` | `auto` + 94 variants | Auto-detect or force a specific language. |
| `language_pack` | COMBO | `auto` | `auto` + 38 packs | Auto-select the best pack or override manually. |
| `beam` | INT | `4` | `1–8` | `4` for balanced accuracy; `1` for fastest decoding. |
| `hints` | STRING | empty | multiline text | Optional comma-separated hotwords or terminology. |
| `output_format` | COMBO | `none` | `none` / `txt` / `srt` | File format to save on disk. `none` returns node outputs only without writing a file. |
| `output_path` | STRING | empty | file or folder path | Optional save path (relative paths start at `ComfyUI/output/`). Leave empty to auto-save in `ComfyUI/output/ComfyUI-TinyASR/`. |
| `split_mode` | COMBO | `split_by_punctuation_or_pause_or_length` | 6 split modes | Rule for splitting words into subtitle lines. The default balances punctuation, silence pauses, and line length. |
| `max_gap_sec` | FLOAT | `0.6` | `0.0–8.0` | Maximum silence gap (seconds) before starting a new subtitle cue. |
| `max_chars` | INT | `80` | `0–200` | Soft character limit per subtitle line (`0` disables the limit). |
| `unload_models` | BOOLEAN | `true` | `true` / `false` | Frees loaded packs from RAM after the run. |

## Recommended Settings

- **Voice recording input**: `RecordAudio` → `ASR (TinyASR)` with `language: auto`, `beam: 4`, `unload_models: false` while iterating.
- **English / European subtitles**: `output_format: srt`, `max_gap_sec: 0.6`, `max_chars: 80`.
- **Chinese / Japanese / Korean subtitles**: Set `max_chars` to `24–28` for shorter, single-line cues.
- **Custom names or jargon**: Add comma-separated phrases in `hints` (e.g. `AILab, TinyASR, ComfyUI`).

## Model Zoo & Manual Download

All required models download automatically on first use from [`1038lab/TinyASR`](https://huggingface.co/1038lab/TinyASR) into `ComfyUI/models/tinyasr/` and run completely offline afterward.

For offline machines or restricted networks (you can also set `HF_ENDPOINT=https://hf-mirror.com` before starting ComfyUI), place downloaded `.gz` archives directly into `ComfyUI/models/tinyasr/` — the node unpacks them automatically on first run.

### Helper Models (Required / Recommended)

| Model File | Size | Role | Direct Download |
|---|---|---|---|
| `silero_vad.onnx.gz` | 1.9 MB | Voice activity detection (required) | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/silero_vad.onnx.gz) |
| `tinylid.bin.gz` | 3.7 MB | Auto language detection when `language = auto` | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/tinylid.bin.gz) |
| `tinypar.tpar.gz` | 0.7 MB | Paragraph & line-break hints for subtitles | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/tinypar.tpar.gz) |

### Common Language Packs (38 Packs / 94 Variants Total)

| Pack File | Size | Covered Languages | Direct Download |
|---|---|---|---|
| `en-ru-uk.tzf.gz` | 33.4 MB | English, Russian, Ukrainian | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/en-ru-uk.tzf.gz) |
| `zh.tzf.gz` | 37.2 MB | Chinese (Simplified & Traditional) | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/zh.tzf.gz) |
| `yue.tzf.gz` | 39.7 MB | Cantonese | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/yue.tzf.gz) |
| `ja.tzf.gz` | 38.8 MB | Japanese | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/ja.tzf.gz) |
| `ko.tzf.gz` | 37.8 MB | Korean | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/ko.tzf.gz) |
| `en-es-it-pt.tzf.gz` | 32.2 MB | Spanish, Italian, Portuguese | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/en-es-it-pt.tzf.gz) |
| `fr-de.tzf.gz` | 32.3 MB | French, German | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/fr-de.tzf.gz) |
| All 38 language packs | 30–40 MB each | 94 language variants | [Browse all packs](https://huggingface.co/1038lab/TinyASR/tree/main/models) |

**Expected Folder Layout**:
```text
ComfyUI/models/tinyasr/
├── silero_vad.onnx          # (or .gz — unpacked automatically on first run)
├── tinylid.bin
├── tinypar.tpar
├── en-ru-uk.tzf
└── zh.tzf
```

## Choosing Between TinyASR and QwenASR

| Aspect | **ComfyUI-TinyASR** | [ComfyUI-QwenASR](https://github.com/1038lab/ComfyUI-QwenASR) |
|---|---|---|
| Hardware & VRAM | **CPU only (0 GB VRAM)** | GPU (several GB VRAM) |
| Download size | **30–40 MB per language pack** | Multi-GB model checkpoints |
| Language coverage | **94 variants (38 packs)** | Major languages + high-accuracy Chinese |
| Key strength | Lightweight zero-VRAM transcription, voice recording to text, quick subtitles | Highest accuracy on noisy audio & long-form forced alignment |

## Example Workflows

- [`example_workflows/ComfyUI-TinyASR.json`](example_workflows/ComfyUI-TinyASR.json): Includes two ready-to-run groups:
  1. `RecordAudio` → `ASR (TinyASR)` → `PreviewAny` (voice recording to text)
  2. `LoadAudio` (`jfk.flac`) → `Subtitle (TinyASR)` → `PreviewAny` (subtitle preview + SRT export)
- Sample audio: [`example_workflows/jfk.flac`](example_workflows/jfk.flac) (copy to `ComfyUI/input/` or pick your own audio file).

## Installation

### Option 1: ComfyUI Manager
Search for **`ComfyUI-TinyASR`** in ComfyUI Manager and install directly.

### Option 2: Manual Installation
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/1038lab/ComfyUI-TinyASR.git
cd ComfyUI-TinyASR
pip install -r requirements.txt
```

Restart ComfyUI after installation.

### Supported Platforms
- **Windows (x64)**: Prebuilt runtime included — works out of the box.
- **Linux (x64, Ubuntu 22.04+ / glibc 2.34+)**: Prebuilt runtime included — works out of the box.
- **macOS / ARM64**: Prebuilt binaries are not bundled yet.

## License & Acknowledgments

- **Node pack**: GNU General Public License v3.0 (see [LICENSE](LICENSE)).
- **TinyASR engine & models**: [`dkaraush/tinyasr`](https://github.com/dkaraush/tinyasr) and [`TelegramMessenger/TinyASR`](https://huggingface.co/TelegramMessenger/TinyASR) (Apache-2.0), mirrored at [`1038lab/TinyASR`](https://huggingface.co/1038lab/TinyASR).
- **Related 1038lab ASR pack**: [`ComfyUI-QwenASR`](https://github.com/1038lab/ComfyUI-QwenASR).
