from __future__ import annotations

import gzip
import os
import shutil
import threading
from pathlib import Path

HF_REPO_ID = "1038lab/TinyASR"
FALLBACK_REPO_ID = "TelegramMessenger/TinyASR"
MODEL_PREFIX = "models/"

_DOWNLOAD_LOCK = threading.Lock()


def get_models_dir(models_root: str | Path | None = None) -> Path:
    if models_root is not None:
        return Path(models_root)
    env_dir = os.environ.get("COMFYUI_TINYASR_MODELS_DIR", "").strip() or os.environ.get("TINYASR_MODELS_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    return Path(__file__).resolve().parents[3] / "models" / "tinyasr"


def _extract_gzip(src: Path, dst: Path) -> None:
    tmp = dst.with_name(dst.name + ".part")
    try:
        with gzip.open(src, "rb") as fin, open(tmp, "wb") as fout:
            shutil.copyfileobj(fin, fout, 1024 * 1024)
        if tmp.stat().st_size <= 0:
            raise OSError("empty model file")
        os.replace(tmp, dst)
    except Exception:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _download_archive(name: str, base: Path, repo_id: str, log) -> Path:
    from huggingface_hub import hf_hub_download

    remote_path = MODEL_PREFIX + name + ".gz"
    repo = os.environ.get("TINYASR_HF_REPO", "").strip() or repo_id
    try:
        log(f"Downloading {remote_path} from {repo} -> {base}")
        return Path(hf_hub_download(repo_id=repo, filename=remote_path, local_dir=str(base)))
    except Exception as exc:
        if repo == FALLBACK_REPO_ID:
            raise
        log(f"Download from {repo} failed ({exc}); falling back to {FALLBACK_REPO_ID}")
        log(f"Downloading {remote_path} from {FALLBACK_REPO_ID} -> {base}")
        path = hf_hub_download(repo_id=FALLBACK_REPO_ID, filename=remote_path, local_dir=str(base))
        return Path(path)


def ensure_model(
    name: str,
    models_root: str | Path | None = None,
    repo_id: str = HF_REPO_ID,
    log=None,
    force: bool = False,
) -> Path:
    logf = log or (lambda message: print(f"[TinyASR] {message}", flush=True))
    base = get_models_dir(models_root)
    dest = base / name
    if not force and dest.exists() and dest.stat().st_size > 0:
        return dest

    with _DOWNLOAD_LOCK:
        if not force and dest.exists() and dest.stat().st_size > 0:
            return dest
        base.mkdir(parents=True, exist_ok=True)

        archive = base / (name + ".gz")
        if force:
            for stale in (dest, archive):
                try:
                    stale.unlink()
                except OSError:
                    pass
        elif archive.exists() and archive.stat().st_size > 0:
            logf(f"Extracting cached {archive.name}")
            try:
                _extract_gzip(archive, dest)
                try:
                    archive.unlink()
                except OSError:
                    pass
                return dest
            except Exception as exc:
                logf(f"Cached archive {archive.name} is damaged ({exc}); downloading again")
                try:
                    archive.unlink()
                except OSError:
                    pass

        try:
            archive_path = _download_archive(name, base, repo_id, logf)
        except Exception as exc:
            raise RuntimeError(f"Failed to download {name}.gz: {exc}") from exc

        try:
            _extract_gzip(archive_path, dest)
        finally:
            try:
                archive_path.unlink()
            except OSError:
                pass
            parent = archive_path.parent
            if parent != base:
                try:
                    parent.rmdir()
                except OSError:
                    pass

        logf(f"Saved {dest} ({dest.stat().st_size / 1048576:.1f} MiB)")
        return dest
