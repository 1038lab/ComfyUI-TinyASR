<div align="center">

# **ComfyUI-TinyASR**

<p>
  <a href="https://github.com/1038lab/ComfyUI-TinyASR/stargazers"><img src="https://img.shields.io/github/stars/1038lab/ComfyUI-TinyASR?style=flat&logo=github&color=181717" alt="GitHub Stars" /></a>
  <a href="https://huggingface.co/1038lab/TinyASR"><img src="https://img.shields.io/badge/Hugging%20Face-1038lab%2FTinyASR-FFD21E?style=flat&logo=huggingface&logoColor=FFD21E" alt="Hugging Face" /></a>
  <a href="https://www.youtube.com/@Ai-Lab-1038"><img src="https://img.shields.io/badge/YouTube-%40Ai--Lab--1038-FF0000?style=flat&logo=youtube&logoColor=white" alt="YouTube" /></a>
  <a href="https://x.com/1038lab"><img src="https://img.shields.io/badge/-%401038lab-181717?style=flat&logo=x&logoColor=white" alt="X" /></a>
  <a href="https://github.com/1038lab/ComfyUI-TinyASR/blob/main/LICENSE"><img src="https://img.shields.io/github/license/1038lab/ComfyUI-TinyASR?style=flat&color=blue" alt="License" /></a>
</p>

[English](README.md) | **中文**

</div>

**ComfyUI-TinyASR** 是面向 ComfyUI 的超轻量、纯 CPU 语音转文字与字幕生成节点包。它把不同语言拆分成了彼此独立的 **30–40 MB 小文件**，用到哪种语言才按需下载对应语言包（无需动辄下载几 GB 大模型）；即便完全在 **CPU 环境下也几乎秒出结果**（约 5–10 倍实时，例如 11 秒音频仅需约 2 秒），全程 **0 显存占用**。

接入任意 `AUDIO` 输入（`RecordAudio`、`LoadAudio` 或 TTS/视频音频）后，节点会自动转为 16 kHz 单声道、自动识别语种，并直接输出纯文本或带时间轴的 SRT/TXT 字幕。

![ComfyUI-TinyASR](https://github.com/user-attachments/assets/1e63f169-8488-423c-9527-d35062cd8e67)

## News & Updates

- **2026/12/31**：ComfyUI-TinyASR 更新至 **v1.0.1**（ [update.md](update.md#v101-20261231) ）—— 新增 7 种语言 ComfyUI 界面本地化、模型文件损坏自动重下修复以及多段音频 Batch 警告提示。
- **2026/12/30**：ComfyUI-TinyASR 更新至 **v1.0.0**（ [update.md](update.md#v100-20261230) ）—— 首发 `ASR (TinyASR)` 与 `Subtitle (TinyASR)` 两个节点。

## What You Can Accomplish

| 使用场景 | 推荐连线方式 | 说明 |
|---|---|---|
| **麦克风录音转文字 / 提示词** | `RecordAudio` → `ASR (TinyASR)` → `PreviewAny` / 提示词节点 | 零显存占用，录完即转，可直接接到提示词节点。 |
| **给音频或视频生成 SRT / TXT 字幕** | `LoadAudio` → `Subtitle (TinyASR)` → `PreviewAny` | 将 `output_format` 设为 `srt` 或 `txt` 即可自动保存字幕文件。 |
| **多语种按需离线转写** | `language` 保持 `auto` | 自动识别 74 种口语（共 38 个包、94 种变体），只下载实际用到的语言包。 |

## Nodes & Parameters (`🧪AILab/🎙️TinyASR`)

### 1. `ASR (TinyASR)`
快速语音转文字节点。
- **输出端口**：
  - `TEXT`（`STRING`）：完整转写文本。

| 参数 | 类型 | 默认值 | 可选项 | 作用说明 |
|---|---|---|---|---|
| `audio` | AUDIO | 必填 | — | 任意 ComfyUI `AUDIO` 输入，自动重采样并混音为 16 kHz 单声道。 |
| `language` | COMBO | `auto` | `auto` + 94 种变体 | `auto` 自动检测语种；指定具体语言可跳过检测，只下载对应语言包。 |
| `language_pack` | COMBO | `auto` | `auto` + 38 个语言包 | 绝大多数情况保持 `auto`；仅当同一语言出现在多个包中（如 `en-ru-uk` 与 `en-fa`）且想手动指定时才需修改。 |
| `beam` | INT | `4` | `1–8` | 识别精度与速度权衡：`4` 兼顾质量与速度，`1` 为最快草稿模式。 |
| `hints` | STRING | 空 | 多行文本 | 可选的人名、品牌或专业术语（逗号分隔），提高专有名词识别准确度。 |
| `unload_models` | BOOLEAN | `true` | `true` / `false` | 每次运行后释放内存中的语言包；连续跑多段音频时关闭可减少重复加载时间。 |

### 2. `Subtitle (TinyASR)`
带智能断句、时间轴与字幕文件导出的节点。
- **输出端口**：
  - `TEXT`（`STRING`）：完整转写文本。
  - `SUBTITLES`（`STRING`）：按 `开始-结束: 文本` 格式排列的字幕行（单位秒）。
  - `OUTPUT_PATH`（`STRING`）：导出的 `.srt` / `.txt` 文件路径（`output_format` 为 `none` 时为空）。

| 参数 | 类型 | 默认值 | 可选项 | 作用说明 |
|---|---|---|---|---|
| `audio` | AUDIO | 必填 | — | 需要生成字幕的音频输入。 |
| `language` | COMBO | `auto` | `auto` + 94 种变体 | 自动检测或强制指定语言。 |
| `language_pack` | COMBO | `auto` | `auto` + 38 个语言包 | 自动选包或手动覆盖。 |
| `beam` | INT | `4` | `1–8` | `4` 兼顾质量，`1` 速度最快。 |
| `hints` | STRING | 空 | 多行文本 | 可选热词或术语提示（逗号分隔）。 |
| `output_format` | COMBO | `none` | `none` / `txt` / `srt` | 控制写入磁盘的文件格式；`none` 仅输出节点结果，不写文件。 |
| `output_path` | STRING | 空 | 文件或目录路径 | 可选保存路径（相对路径基于 `ComfyUI/output/`）；留空自动保存到 `ComfyUI/output/ComfyUI-TinyASR/`。 |
| `split_mode` | COMBO | `split_by_punctuation_or_pause_or_length` | 6 种切分模式 | 字幕分行规则，默认同时结合标点、静音停顿与行长。 |
| `max_gap_sec` | FLOAT | `0.6` | `0.0–8.0` | 触发新字幕条的最大静音间隔（秒）。 |
| `max_chars` | INT | `80` | `0–200` | 每行字幕的软字符上限（`0` 表示不限制）。 |
| `unload_models` | BOOLEAN | `true` | `true` / `false` | 运行结束后释放已加载的语言包缓存。 |

## Recommended Settings

- **麦克风录音输入**：`RecordAudio` → `ASR (TinyASR)`，`language: auto`、`beam: 4`，连续使用时可关闭 `unload_models`。
- **英文 / 欧语字幕**：`output_format: srt`、`max_gap_sec: 0.6`、`max_chars: 80`。
- **中文 / 日文 / 韩文字幕**：将 `max_chars` 调为 `24–28`，单行显示更紧凑自然。
- **专有名词纠偏**：在 `hints` 中填入逗号分隔的词条（如 `AILab, TinyASR, ComfyUI`）。

## Model Zoo & Manual Download

所有模型在首次运行时自动从 [`1038lab/TinyASR`](https://huggingface.co/1038lab/TinyASR) 下载到 `ComfyUI/models/tinyasr/`，缓存后即可完全离线运行。

如处于离线环境或网络受限（也可在启动 ComfyUI 前设置 `HF_ENDPOINT=https://hf-mirror.com`），可直接下载下方 `.gz` 文件放入 `ComfyUI/models/tinyasr/`，节点首次运行时会自动解压。

### 辅助模型（必需 / 推荐）

| 模型文件 | 大小 | 作用 | 直接下载 |
|---|---|---|---|
| `silero_vad.onnx.gz` | 1.9 MB | 语音活动检测（必需） | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/silero_vad.onnx.gz) |
| `tinylid.bin.gz` | 3.7 MB | `language = auto` 时的自动语种检测 | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/tinylid.bin.gz) |
| `tinypar.tpar.gz` | 0.7 MB | 字幕段落与换行提示 | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/tinypar.tpar.gz) |

### 常用语言包（共 38 个包 / 94 种语言变体）

| 语言包文件 | 大小 | 覆盖语言 | 直接下载 |
|---|---|---|---|
| `zh.tzf.gz` | 37.2 MB | 中文（简体 / 繁体） | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/zh.tzf.gz) |
| `en-ru-uk.tzf.gz` | 33.4 MB | 英语、俄语、乌克兰语 | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/en-ru-uk.tzf.gz) |
| `yue.tzf.gz` | 39.7 MB | 粤语 | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/yue.tzf.gz) |
| `ja.tzf.gz` | 38.8 MB | 日语 | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/ja.tzf.gz) |
| `ko.tzf.gz` | 37.8 MB | 韩语 | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/ko.tzf.gz) |
| `en-es-it-pt.tzf.gz` | 32.2 MB | 西班牙语、意大利语、葡萄牙语 | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/en-es-it-pt.tzf.gz) |
| `fr-de.tzf.gz` | 32.3 MB | 法语、德语 | [Download](https://huggingface.co/1038lab/TinyASR/resolve/main/models/fr-de.tzf.gz) |
| 全部 38 个语言包 | 每个 30–40 MB | 94 种语言变体 | [查看完整列表](https://huggingface.co/1038lab/TinyASR/tree/main/models) |

**模型目录结构**：
```text
ComfyUI/models/tinyasr/
├── silero_vad.onnx          # （或直接放 .gz，首次运行会自动解压）
├── tinylid.bin
├── tinypar.tpar
├── zh.tzf
└── en-ru-uk.tzf
```

## TinyASR 与 QwenASR 如何选择

| 维度 | **ComfyUI-TinyASR** | [ComfyUI-QwenASR](https://github.com/1038lab/ComfyUI-QwenASR) |
|---|---|---|
| 硬件与显存 | **纯 CPU（0 GB 显存）** | GPU（需数 GB 显存） |
| 下载体积 | **每语言包 30–40 MB** | 数 GB 模型权重 |
| 语言覆盖 | **94 种变体（38 个包）** | 主流语种 + 高精度中文 |
| 适用场景 | 零显存轻量转写、麦克风录音转文字、快速字幕导出 | 嘈杂音频高精度转写、长音频词级强制对齐 |

## Example Workflows

- [`example_workflows/ComfyUI-TinyASR.json`](example_workflows/ComfyUI-TinyASR.json)：内置两组即开即用流程：
  1. `RecordAudio` → `ASR (TinyASR)` → `PreviewAny`（麦克风录音转写）
  2. `LoadAudio`（`jfk.flac`）→ `Subtitle (TinyASR)` → `PreviewAny`（字幕预览与 SRT 导出）
- 示例音频：[`example_workflows/jfk.flac`](example_workflows/jfk.flac)（复制到 `ComfyUI/input/` 或替换为自己的音频）。

## Installation

### 方式一：ComfyUI Manager
在 ComfyUI Manager 中搜索 **`ComfyUI-TinyASR`** 直接安装。

### 方式二：手动安装
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/1038lab/ComfyUI-TinyASR.git
cd ComfyUI-TinyASR
pip install -r requirements.txt
```

安装完成后重启 ComfyUI 即可。

### 支持的系统平台
- **Windows (x64)**：已内置预编译运行库，开箱即用。
- **Linux (x64，Ubuntu 22.04+ / glibc 2.34+)**：已内置预编译运行库，开箱即用。
- **macOS / ARM64**：暂未内置预编译库。

## License & Acknowledgments

- **本节点包**：GNU General Public License v3.0（见 [LICENSE](LICENSE)）。
- **TinyASR 引擎与模型**：[`dkaraush/tinyasr`](https://github.com/dkaraush/tinyasr) 与 [`TelegramMessenger/TinyASR`](https://huggingface.co/TelegramMessenger/TinyASR)（Apache-2.0），模型镜像位于 [`1038lab/TinyASR`](https://huggingface.co/1038lab/TinyASR)。
- **1038lab 相关 ASR 节点**：[`ComfyUI-QwenASR`](https://github.com/1038lab/ComfyUI-QwenASR)。
