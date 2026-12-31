from __future__ import annotations

from ..tinyasr_core import native, text as text_utils
from .AILab_utils import (
    LANGUAGE_OPTIONS,
    PACK_OPTIONS,
    SR,
    lang_tag,
    normalize_audio,
    resolve_language,
    resolve_pack,
    section_log,
    unload_if_requested,
)


class AILab_TinyASR:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO", {"tooltip": "Audio input to transcribe (any sample rate; converted to 16 kHz mono)."}),
            },
            "optional": {
                "language": (LANGUAGE_OPTIONS, {"default": "auto", "tooltip": "Force a language or let tinylid auto-detect it. Each language uses its own 30-40 MB INT4 language pack, downloaded on first use."}),
                "language_pack": (PACK_OPTIONS, {"default": "auto", "tooltip": "Optional language pack override when a language exists in several packs (e.g. 'fa' for Persian instead of 'en-fa'). 'auto' picks the best pack for the language."}),
                "beam": ("INT", {"default": 4, "min": 1, "max": 8, "step": 1, "tooltip": "Beam width of the full-context pass: 4 = balanced accuracy (default), 1 = fastest greedy decoding."}),
                "hints": ("STRING", {"default": "", "multiline": True, "placeholder": "Optional: Context hotwords, names, or terminology...", "tooltip": "Optional context biasing text (names, brands, jargon) to improve recognition."}),
                "unload_models": ("BOOLEAN", {"default": True, "tooltip": "Unload cached language packs and the language detector after inference."}),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("TEXT",)
    FUNCTION = "transcribe"
    CATEGORY = "🧪AILab/🎙️TinyASR"

    def transcribe(
        self,
        audio,
        language="auto",
        language_pack="auto",
        beam=4,
        hints="",
        unload_models=True,
    ):
        log = section_log("ASR")
        pcm = normalize_audio(audio, log=log)
        if pcm is None or pcm.size == 0:
            log("Error: Invalid or missing audio input.")
            return ("",)

        lang = resolve_language(language)
        pack = resolve_pack(language_pack)
        ctx = hints.strip() if isinstance(hints, str) else ""
        log(f"Transcribing audio ({pcm.size / float(SR):.1f}s, language: {lang})...")

        result = native.transcribe(
            pcm,
            language=lang,
            beam=beam,
            context=ctx,
            pack=pack,
            log=log,
        )
        text = text_utils.clean_text(result["text"]) if result["text"] else ""
        code = result["language"] or ""

        if not code:
            log("No speech detected.")
        else:
            origin = "detected" if result["detected"] else "manual"
            prob = result.get("prob")
            extra = f", prob: {prob:.2f}" if isinstance(prob, float) else ""
            log(f"Transcription complete: {len(text)} characters, language: {lang_tag(code)} ({origin}{extra}), pack: {result['pack']}.")

        unload_if_requested(unload_models, log)
        return (text,)


NODE_CLASS_MAPPINGS = {
    "AILab_TinyASR": AILab_TinyASR,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "AILab_TinyASR": "ASR (TinyASR)",
}
