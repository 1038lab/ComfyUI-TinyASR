from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from ..tinyasr_core import native, text as text_utils
from ..tinyasr_core.catalog import LANGS, PACKS

_LOG_PREFIX = "[TinyASR]"
_NODE_DIR = Path(__file__).resolve().parent.parent
SR = native.SR


def language_options() -> List[str]:
    options = ["auto"]
    for code, info in LANGS.items():
        options.append(f"{info['en']} ({code})")
    return options


def pack_options() -> List[str]:
    options = ["auto"]
    for key, info in PACKS.items():
        names = list(dict.fromkeys(item[2].split(" (", 1)[0] for item in info["langs"]))
        options.append(f"{' / '.join(names)} ({key})")
    return options


LANGUAGE_OPTIONS = language_options()
PACK_OPTIONS = pack_options()


def _extract_code(raw: str) -> str:
    match = re.search(r"\(([^()]+)\)\s*$", raw)
    if match:
        return match.group(1).strip()
    return raw.split(" - ", 1)[0].strip()


def resolve_language(value: str) -> str:
    raw = (value or "auto").strip()
    if not raw or raw.lower() == "auto":
        return "auto"
    code = _extract_code(raw)
    resolved = native.canonical_lang(code)
    if resolved is None:
        raise ValueError(
            f"Unsupported TinyASR language '{value}'. Pick 'auto' or a language from the list."
        )
    return resolved


def resolve_pack(value: str) -> str:
    raw = (value or "auto").strip()
    if not raw or raw.lower() == "auto":
        return "auto"
    key = _extract_code(raw)
    if key not in PACKS:
        raise ValueError(
            f"Unsupported TinyASR language pack '{value}'. Pick 'auto' or a pack from the list."
        )
    return key


def lang_tag(code: str) -> str:
    info = LANGS.get(code)
    return f"{code} ({info['en']})" if info else (code or "unknown")


def resample(wave: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    if src_sr == dst_sr or wave.size == 0:
        return wave
    try:
        import torch
        import torchaudio.functional as F

        tensor = torch.from_numpy(np.ascontiguousarray(wave, dtype=np.float32))
        return F.resample(tensor, int(src_sr), int(dst_sr)).cpu().numpy().astype(np.float32)
    except Exception:
        pass
    n_out = max(1, int(round(wave.size * float(dst_sr) / float(src_sr))))
    x_old = np.linspace(0.0, 1.0, wave.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
    return np.interp(x_new, x_old, wave).astype(np.float32)


def normalize_audio(audio, target_sr: int = SR, log=None) -> Optional[np.ndarray]:
    if audio is None or not isinstance(audio, dict):
        return None
    waveform = audio.get("waveform")
    sample_rate = audio.get("sample_rate")
    if waveform is None or sample_rate is None:
        return None
    try:
        if hasattr(waveform, "detach"):
            wave = waveform.detach().cpu().float().numpy()
        else:
            wave = np.asarray(waveform, dtype=np.float32)
        if wave.ndim == 3:
            if wave.shape[0] > 1:
                msg = f"Warning: Batch of {wave.shape[0]} audio clips received; transcribing the first clip only."
                if log is not None:
                    log(msg)
                else:
                    print(f"{_LOG_PREFIX} {msg}", flush=True)
            wave = wave[0]
        if wave.ndim == 2:
            if wave.shape[0] <= 8 and wave.shape[1] > wave.shape[0]:
                wave = wave.mean(axis=0)
            else:
                wave = wave.mean(axis=-1)
        wave = np.ascontiguousarray(wave.reshape(-1), dtype=np.float32)
        sr = int(sample_rate)
        if sr <= 0:
            return None
        if sr != target_sr:
            wave = resample(wave, sr, target_sr)
        wave = np.nan_to_num(wave, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
        return np.ascontiguousarray(wave)
    except Exception as exc:
        print(f"{_LOG_PREFIX} Failed to read audio input: {exc}", flush=True)
        return None


def section_log(section: str):
    def _log(message: str) -> None:
        print(f"{_LOG_PREFIX} [{section}] {message}", flush=True)

    return _log


def output_root() -> str:
    try:
        import folder_paths

        return folder_paths.get_output_directory()
    except Exception:
        return os.path.join(str(_NODE_DIR), "output")


def default_output_dir() -> str:
    return os.path.join(output_root(), "ComfyUI-TinyASR")


def is_dir_path(path: str) -> bool:
    if not path:
        return True
    if path.endswith(("/", "\\")):
        return True
    if os.path.isdir(path):
        return True
    return os.path.splitext(os.path.basename(path))[1] == ""


def make_default_filename(ext: str) -> str:
    return f"tinyasr_{time.strftime('%Y%m%d_%H%M%S')}_{time.time_ns() % 1_000_000_000:09d}{ext}"


def save_subtitle_file(groups: List[Dict], text: str, output_format: str, output_path: str) -> str:
    if output_format not in ("txt", "srt"):
        return ""
    out_path = (output_path or "").strip()
    if not out_path:
        out_path = default_output_dir()
    elif not os.path.isabs(out_path):
        out_path = os.path.join(output_root(), out_path)
    ext = ".srt" if output_format == "srt" else ".txt"
    if is_dir_path(out_path):
        out_path = os.path.join(out_path, make_default_filename(ext))
    folder = os.path.dirname(os.path.abspath(out_path))
    if folder:
        os.makedirs(folder, exist_ok=True)
    if output_format == "srt":
        content = text_utils.build_srt(groups) if groups else text
    else:
        content = text_utils.build_subtitle_lines(groups) if groups else text
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(content)
    return out_path


def unload_if_requested(unload_models: bool, log) -> None:
    if unload_models:
        native.unload(log)
