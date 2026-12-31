# ComfyUI-TinyASR Update Log

## V1.0.1 (2026/12/31)
### Localization & Reliability Improvements
- **7-Language UI Support**: Added official ComfyUI localization (`en`, `zh`, `zh-TW`, `ja`, `ko`, `fr`, `ru`) covering node titles, descriptions, parameter labels, tooltips, dropdown options, and output names.
- **Automatic Corrupted Model Recovery**: If a cached language pack or helper model file fails to load (for example after an interrupted write), the node now automatically re-downloads a fresh copy and retries once.
- **Batch Audio Warning**: Added a clear console warning when a multi-clip audio batch (`batch > 1`) is connected, noting that only the first clip is transcribed.

## V1.0.0 (2026/12/30)
### Initial Release
- **Two Dedicated Nodes**: Added `ASR (TinyASR)` for fast speech-to-text transcription and `Subtitle (TinyASR)` for timestamped subtitle generation with built-in `.srt` / `.txt` export.
- **Ultra-Lightweight CPU-Only Engine**: Splits 94 language variants into 38 standalone 30–40 MB packs downloaded on demand, transcribing in seconds on CPU with zero GPU VRAM usage.
- **Automatic Language Detection & Offline Cache**: Automatically detects spoken languages, downloads only the required pack from `1038lab/TinyASR` into `ComfyUI/models/tinyasr/`, and runs fully offline afterward.
- **Cross-Platform Prebuilt Runtimes**: Ships ready-to-use runtimes for Windows x64 and Linux x64 (Ubuntu 22.04+).
- **Smart Subtitle Grouping**: Balances punctuation, silence pauses, and line length for clean subtitles, with nanosecond-unique default filenames to prevent overwrites during rapid batch runs.
- **Workflow & Documentation**: Includes ready-to-run `RecordAudio` + `LoadAudio` example workflows, bilingual README manuals, and 1038lab slate-navy node styling.
