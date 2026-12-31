from __future__ import annotations

import ctypes
import json
import os
import platform
import sys
import threading
import time
from collections import OrderedDict
from ctypes import (
    POINTER,
    c_char_p,
    c_float,
    c_int,
    c_int32,
    c_size_t,
    c_uint32,
    c_void_p,
)
from pathlib import Path
from typing import Callable, Dict, List, Optional

import numpy as np

from . import catalog
from .models import ensure_model
from .text import join_plain

SR = 16000
LIB_VERSION = 10
STEP = 5 * SR
_KEEP_PACKS = 2
_LOG_PREFIX = "[TinyASR]"
_CORE_DIR = Path(__file__).resolve().parent


class TinyAsrError(RuntimeError):
    pass

def canonical_lang(code: Optional[str]) -> Optional[str]:
    if not code:
        return None
    code = str(code).strip()
    if code in catalog.LANGS:
        return code
    low = code.lower()
    for key in catalog.LANGS:
        if key.lower() == low:
            return key
    alias = catalog.LID_ALIAS.get(code) or catalog.LID_ALIAS.get(low)
    if alias and alias in catalog.LANGS:
        return alias
    return None

def pack_for(lang: str) -> str:
    return catalog.LANGS[lang]["pack"]

def lang_label(code: str) -> str:
    info = catalog.LANGS.get(code)
    return info["en"] if info else str(code)

def _platform_tag() -> str:
    sysname = {"win32": "win", "linux": "linux", "darwin": "macos"}.get(sys.platform, sys.platform)
    machine = platform.machine().lower()
    arch = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(machine, machine)
    return f"{sysname}-{arch}"

def _lib_filename() -> str:
    if sys.platform.startswith("win"):
        return "tinyasr.dll"
    if sys.platform == "darwin":
        return "libtinyasr.dylib"
    return "libtinyasr.so"

def find_library() -> Optional[Path]:
    candidates: List[Path] = []
    env = os.environ.get("TINYASR_LIBRARY", "").strip()
    if env:
        candidates.append(Path(env).expanduser())
    candidates.append(_CORE_DIR / "bin" / _platform_tag() / _lib_filename())
    candidates.append(_CORE_DIR / "bin" / _lib_filename())
    for cand in candidates:
        if cand.is_file():
            return cand
    return None

def _bind(lib: ctypes.CDLL) -> None:
    lib.tinyasr_version.argtypes = []
    lib.tinyasr_version.restype = c_uint32

    lib.tinyasr_load_file.argtypes = [c_char_p, c_char_p, c_void_p, c_size_t]
    lib.tinyasr_load_file.restype = c_void_p
    lib.tinyasr_set_para_file.argtypes = [c_void_p, c_char_p, c_void_p, c_size_t]
    lib.tinyasr_set_para_file.restype = c_int
    lib.tinyasr_set_threads.argtypes = [c_void_p, c_uint32]
    lib.tinyasr_set_threads.restype = None
    lib.tinyasr_free.argtypes = [c_void_p]
    lib.tinyasr_free.restype = None
    lib.tinyasr_lang_count.argtypes = [c_void_p]
    lib.tinyasr_lang_count.restype = c_uint32
    lib.tinyasr_lang.argtypes = [c_void_p, c_uint32]
    lib.tinyasr_lang.restype = c_char_p

    lib.tinyasr_file_new.argtypes = [c_void_p, c_char_p, c_uint32, c_void_p, c_size_t]
    lib.tinyasr_file_new.restype = c_void_p
    lib.tinyasr_file_set_context.argtypes = [c_void_p, c_char_p, c_char_p, c_char_p, c_float]
    lib.tinyasr_file_set_context.restype = None
    lib.tinyasr_file_push.argtypes = [c_void_p, c_void_p, c_size_t]
    lib.tinyasr_file_push.restype = None
    lib.tinyasr_file_finish.argtypes = [c_void_p]
    lib.tinyasr_file_finish.restype = None
    lib.tinyasr_file_next.argtypes = [c_void_p]
    lib.tinyasr_file_next.restype = c_char_p
    lib.tinyasr_file_free.argtypes = [c_void_p]
    lib.tinyasr_file_free.restype = None

    lib.tinylid_load.argtypes = [c_void_p, c_size_t]
    lib.tinylid_load.restype = c_void_p
    lib.tinylid_free.argtypes = [c_void_p]
    lib.tinylid_free.restype = None
    lib.tinylid_set_vad.argtypes = [c_void_p, c_void_p, c_size_t]
    lib.tinylid_set_vad.restype = c_int32
    lib.tinylid_set_threads.argtypes = [c_void_p, c_uint32]
    lib.tinylid_set_threads.restype = None
    lib.tinylid_detect.argtypes = [c_void_p, c_void_p, c_size_t, c_char_p, c_void_p, c_size_t, POINTER(c_float)]
    lib.tinylid_detect.restype = c_int32

def _err_text(buf) -> str:
    try:
        return buf.value.decode("utf-8", "replace").strip()
    except Exception:
        return ""

def _err_ptr(buf):
    return ctypes.cast(buf, c_void_p)

class _LoadedPack:
    __slots__ = ("key", "ptr", "langs", "threads")

    def __init__(self, key: str, ptr: int, langs: List[str], threads: int):
        self.key = key
        self.ptr = ptr
        self.langs = langs
        self.threads = threads

_STATE_LOCK = threading.RLock()
_INFER_LOCK = threading.RLock()
_LIB: Optional[ctypes.CDLL] = None
_PACK_CACHE: "OrderedDict[str, _LoadedPack]" = OrderedDict()
_LID: Optional[int] = None

def _logger(log: Optional[Callable[[str], None]]) -> Callable[[str], None]:
    if log is not None:
        return log

    def _default(msg: str) -> None:
        print(f"{_LOG_PREFIX} {msg}", flush=True)

    return _default

def library(log: Optional[Callable[[str], None]] = None) -> ctypes.CDLL:
    global _LIB
    with _STATE_LOCK:
        if _LIB is not None:
            return _LIB
        path = find_library()
        if path is None:
            raise TinyAsrError(
                f"TinyASR native library '{_lib_filename()}' for {_platform_tag()} was not found. "
                "Place it in ComfyUI-TinyASR/tinyasr_core/bin/<platform>/ or set TINYASR_LIBRARY to its path."
            )
        try:
            lib = ctypes.CDLL(str(path))
        except OSError as exc:
            raise TinyAsrError(f"Cannot load native library {path}: {exc}") from exc
        try:
            _bind(lib)
            version = int(lib.tinyasr_version())
        except AttributeError as exc:
            raise TinyAsrError(f"{path} is not a valid TinyASR library: {exc}") from exc
        if version != LIB_VERSION:
            _logger(log)(f"Warning: library version {version} (expected {LIB_VERSION}); continuing anyway")
        _LIB = lib
        return lib

def _resolve_threads() -> int:
    env = os.environ.get("TINYASR_THREADS", "").strip()
    try:
        n = int(env) if env else 0
    except Exception:
        n = 0
    if n <= 0:
        n = min(4, os.cpu_count() or 1)
    return max(1, min(64, n))

def _free_pack_locked(pack: _LoadedPack) -> None:
    lib = _LIB
    if lib is not None and pack.ptr:
        try:
            lib.tinyasr_free(pack.ptr)
        except Exception:
            pass
    pack.ptr = 0

def _get_pack(pack_key: str, log: Optional[Callable[[str], None]] = None) -> _LoadedPack:
    logf = _logger(log)
    with _STATE_LOCK:
        cached = _PACK_CACHE.get(pack_key)
        if cached is not None:
            _PACK_CACHE.move_to_end(pack_key)
            return cached
        if pack_key not in catalog.PACKS:
            raise TinyAsrError(f"Unknown TinyASR language pack: {pack_key}")

        lib = library(logf)
        asr = ensure_model(pack_key + ".tzf", log=logf)
        vad = ensure_model("silero_vad.onnx", log=logf)
        para: Optional[Path]
        try:
            para = ensure_model("tinypar.tpar", log=logf)
        except Exception as exc:
            logf(f"Warning: tinypar model unavailable ({exc}); paragraph splitting disabled")
            para = None

        t0 = time.time()
        err = ctypes.create_string_buffer(512)
        ptr = lib.tinyasr_load_file(
            str(asr).encode("utf-8"), str(vad).encode("utf-8"), _err_ptr(err), len(err)
        )
        if not ptr:
            logf(f"Language pack '{pack_key}' failed to load ({_err_text(err) or 'unknown error'}); re-downloading...")
            asr = ensure_model(pack_key + ".tzf", log=logf, force=True)
            vad = ensure_model("silero_vad.onnx", log=logf, force=True)
            err.value = b""
            ptr = lib.tinyasr_load_file(
                str(asr).encode("utf-8"), str(vad).encode("utf-8"), _err_ptr(err), len(err)
            )
            if not ptr:
                raise TinyAsrError(f"Failed to load language pack '{pack_key}': {_err_text(err) or 'unknown error'}")

        if para is not None:
            err.value = b""
            ok = lib.tinyasr_set_para_file(ptr, str(para).encode("utf-8"), _err_ptr(err), len(err))
            if not ok:
                logf(f"tinypar model failed to load ({_err_text(err)}); re-downloading...")
                try:
                    para = ensure_model("tinypar.tpar", log=logf, force=True)
                    err.value = b""
                    ok = lib.tinyasr_set_para_file(ptr, str(para).encode("utf-8"), _err_ptr(err), len(err))
                except Exception as exc:
                    logf(f"Warning: tinypar re-download failed ({exc}); paragraph splitting disabled")
                    ok = 1
                if not ok:
                    logf(f"Warning: tinypar model was not loaded: {_err_text(err)}")

        threads = _resolve_threads()
        lib.tinyasr_set_threads(ptr, threads)

        count = int(lib.tinyasr_lang_count(ptr))
        langs: List[str] = []
        for i in range(count):
            raw = lib.tinyasr_lang(ptr, i)
            if raw:
                langs.append(raw.decode("utf-8", "replace"))

        pack = _LoadedPack(pack_key, int(ptr), langs, threads)
        _PACK_CACHE[pack_key] = pack
        while len(_PACK_CACHE) > _KEEP_PACKS:
            _, old = _PACK_CACHE.popitem(last=False)
            _free_pack_locked(old)
        logf(
            f"Loaded language pack '{pack_key}' in {time.time() - t0:.2f}s "
            f"(threads={threads}, languages: {', '.join(langs) or 'n/a'})"
        )
        return pack

def _get_lid(logf: Callable[[str], None]) -> int:
    global _LID
    with _STATE_LOCK:
        if _LID is not None:
            return _LID
        lib = library(logf)
        lid_file = ensure_model("tinylid.bin", log=logf)
        vad_file = ensure_model("silero_vad.onnx", log=logf)

        data = lid_file.read_bytes()
        buf = ctypes.create_string_buffer(data, len(data))
        lid = lib.tinylid_load(ctypes.cast(buf, c_void_p), len(data))
        if not lid:
            logf("tinylid.bin failed to load; re-downloading...")
            lid_file = ensure_model("tinylid.bin", log=logf, force=True)
            data = lid_file.read_bytes()
            buf = ctypes.create_string_buffer(data, len(data))
            lid = lib.tinylid_load(ctypes.cast(buf, c_void_p), len(data))
            if not lid:
                raise TinyAsrError("Failed to load language identification model (tinylid.bin)")

        vad_data = vad_file.read_bytes()
        vbuf = ctypes.create_string_buffer(vad_data, len(vad_data))
        rc = int(lib.tinylid_set_vad(lid, ctypes.cast(vbuf, c_void_p), len(vad_data)))
        if rc != 0:
            logf("silero_vad.onnx failed to bind to tinylid; re-downloading...")
            vad_file = ensure_model("silero_vad.onnx", log=logf, force=True)
            vad_data = vad_file.read_bytes()
            vbuf = ctypes.create_string_buffer(vad_data, len(vad_data))
            rc = int(lib.tinylid_set_vad(lid, ctypes.cast(vbuf, c_void_p), len(vad_data)))
            if rc != 0:
                lib.tinylid_free(lid)
                raise TinyAsrError("Failed to bind silero_vad.onnx to tinylid")
        try:
            lib.tinylid_set_threads(lid, _resolve_threads())
        except Exception:
            pass
        _LID = int(lid)
        return _LID

def _as_pcm(pcm) -> np.ndarray:
    arr = np.ascontiguousarray(pcm, dtype=np.float32).reshape(-1)
    if arr.size and not np.isfinite(arr).all():
        arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
    return arr

def _detect_locked(pcm: np.ndarray, logf: Callable[[str], None]) -> Optional[Dict]:
    lib = library(logf)
    lid = _get_lid(logf)
    candidates = ",".join(catalog.DETECTABLE).encode("utf-8")
    out = ctypes.create_string_buffer(32)
    prob = c_float(0.0)
    window = 60 * SR
    pos = 0
    while pos < len(pcm):
        seg = np.ascontiguousarray(pcm[pos : pos + window], dtype=np.float32)
        if seg.size < int(0.2 * SR):
            break
        rc = int(
            lib.tinylid_detect(
                lid, seg.ctypes.data, seg.size, candidates, ctypes.cast(out, c_void_p), len(out), ctypes.byref(prob)
            )
        )
        if rc == 1:
            raw = out.value.decode("utf-8", "replace").strip()
            code = canonical_lang(raw)
            if code is None:
                logf(f"Detected language '{raw}' is not in the TinyASR catalog; ignoring")
                return None
            return {"code": code, "raw": raw, "prob": float(prob.value), "detected": True}
        pos += window
    return None

def transcribe(
    pcm,
    language: str = "auto",
    beam: int = 4,
    context: str = "",
    context_score: float = 1.5,
    pack: Optional[str] = None,
    log: Optional[Callable[[str], None]] = None,
) -> Dict:
    logf = _logger(log)
    arr = _as_pcm(pcm)
    duration = arr.size / float(SR)
    empty = {
        "text": "",
        "language": "",
        "language_name": "",
        "prob": None,
        "words": [],
        "pack": "",
        "duration": duration,
        "detected": False,
    }
    if arr.size < int(0.15 * SR):
        return empty

    requested = (language or "auto").strip()
    auto = requested.lower() == "auto"
    try:
        beam_n = max(1, min(8, int(beam)))
    except Exception:
        beam_n = 4

    with _INFER_LOCK:
        prob: Optional[float] = None
        if auto:
            found = _detect_locked(arr, logf)
            if not found:
                logf("No speech detected (or language not recognized).")
                return empty
            code = found["code"]
            prob = found["prob"]
        else:
            code = canonical_lang(requested)
            if code is None:
                raise TinyAsrError(
                    f"Unsupported language '{requested}'. Use 'auto' or one of the language codes offered by the node."
                )

        pack_key = pack_for(code)
        chosen = str(pack).strip() if pack else ""
        if chosen and chosen.lower() != "auto":
            if chosen not in catalog.PACKS:
                raise TinyAsrError(f"Unknown language pack '{chosen}'.")
            codes = {str(item[0]) for item in (catalog.PACKS[chosen].get("langs") or [])}
            if code in codes:
                pack_key = chosen
            else:
                logf(f"Language pack '{chosen}' has no language '{code}'; using '{pack_key}' instead.")
        loaded = _get_pack(pack_key, logf)
        lib = library(logf)

        t0 = time.time()
        err = ctypes.create_string_buffer(512)
        f = lib.tinyasr_file_new(loaded.ptr, code.encode("utf-8"), beam_n, _err_ptr(err), len(err))
        if not f:
            raise TinyAsrError(
                f"Failed to start transcription (language '{code}', pack '{pack_key}'): {_err_text(err) or 'unknown error'}"
            )
        words: List[Dict] = []
        try:
            ctx = (context or "").strip() if isinstance(context, str) else ""
            if ctx:
                try:
                    score = float(context_score)
                except Exception:
                    score = 1.5
                lib.tinyasr_file_set_context(
                    f, ctx.encode("utf-8"), None, None, c_float(score if score > 0 else 1.5)
                )

            def drain() -> None:
                while True:
                    raw = lib.tinyasr_file_next(f)
                    if raw is None:
                        break
                    try:
                        piece = json.loads(raw.decode("utf-8", "replace"))
                    except Exception as exc:
                        raise TinyAsrError(f"Invalid transcription output: {exc}") from exc
                    if isinstance(piece, list):
                        words.extend(piece)

            for off in range(0, arr.size, STEP):
                chunk = np.ascontiguousarray(arr[off : off + STEP], dtype=np.float32)
                lib.tinyasr_file_push(f, chunk.ctypes.data, chunk.size)
                drain()
            lib.tinyasr_file_finish(f)
            drain()
        finally:
            lib.tinyasr_file_free(f)

        text = join_plain(words).strip()
        elapsed = time.time() - t0
        logf(
            f"Transcribed {duration:.1f}s of audio in {elapsed:.2f}s "
            f"(language: {code}{', auto' if auto else ''}, beam: {beam_n}, pack: {pack_key}, words: {len(words)})"
        )
        return {
            "text": text,
            "language": code,
            "language_name": lang_label(code),
            "prob": prob,
            "words": words,
            "pack": pack_key,
            "duration": duration,
            "detected": auto,
        }

def unload(log: Optional[Callable[[str], None]] = None) -> None:
    global _LID
    logf = _logger(log)
    with _INFER_LOCK:
        with _STATE_LOCK:
            lib = _LIB
            count = len(_PACK_CACHE)
            if lib is not None:
                for pack in _PACK_CACHE.values():
                    _free_pack_locked(pack)
                if _LID is not None:
                    try:
                        lib.tinylid_free(_LID)
                    except Exception:
                        pass
            _PACK_CACHE.clear()
            _LID = None
            if count or lib is not None:
                logf("Unloaded cached TinyASR models.")
