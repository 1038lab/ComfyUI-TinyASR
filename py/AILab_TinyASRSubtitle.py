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
    save_subtitle_file,
    section_log,
    unload_if_requested,
)


class AILab_TinyASRSubtitle:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO", {"tooltip": "Audio input to transcribe (any sample rate; converted to 16 kHz mono)."}),
            },
            "optional": {
                "language": (LANGUAGE_OPTIONS, {"default": "auto", "tooltip": "Force a language or let tinylid auto-detect it."}),
                "language_pack": (PACK_OPTIONS, {"default": "auto", "tooltip": "Optional language pack override when a language exists in several packs. 'auto' picks the best pack for the language."}),
                "beam": ("INT", {"default": 4, "min": 1, "max": 8, "step": 1, "tooltip": "Beam width of the full-context pass: 4 = balanced accuracy (default), 1 = fastest greedy decoding."}),
                "hints": ("STRING", {"default": "", "multiline": True, "placeholder": "Optional: Context hotwords, names, or terminology...", "tooltip": "Optional context biasing text (names, brands, jargon) to improve recognition."}),
                "output_format": (["none", "txt", "srt"], {"default": "none", "tooltip": "File save format only (does not change the subtitle output)."}),
                "output_path": ("STRING", {"default": "", "multiline": False, "tooltip": "Optional output file path (relative goes to ComfyUI output). Leave empty to save into the default folder."}),
                "split_mode": (text_utils.SPLIT_MODES, {"default": "split_by_punctuation_or_pause_or_length", "tooltip": "Sentence splitting strategy for subtitle cues. Punctuation + pause + length gives balanced, readable subtitles."}),
                "max_gap_sec": ("FLOAT", {"default": 0.6, "min": 0.0, "max": 8.0, "step": 0.1, "tooltip": "Max silence gap (seconds) that still splits a subtitle cue when pause splitting is enabled."}),
                "max_chars": ("INT", {"default": 80, "min": 0, "max": 200, "tooltip": "Soft max characters per cue (0 = no limit)."}),
                "unload_models": ("BOOLEAN", {"default": True, "tooltip": "Unload cached language packs and the language detector after inference."}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("TEXT", "SUBTITLES", "OUTPUT_PATH")
    FUNCTION = "transcribe"
    CATEGORY = "🧪AILab/🎙️TinyASR"

    def transcribe(
        self,
        audio,
        language="auto",
        language_pack="auto",
        beam=4,
        hints="",
        output_format="none",
        output_path="",
        split_mode="split_by_punctuation_or_pause_or_length",
        max_gap_sec=0.6,
        max_chars=80,
        unload_models=True,
    ):
        log = section_log("Subtitle")
        pcm = normalize_audio(audio, log=log)
        if pcm is None or pcm.size == 0:
            log("Error: Invalid or missing audio input.")
            return ("", "", "")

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
        groups = text_utils.group_words(
            result["words"], split_mode=split_mode, max_gap_sec=max_gap_sec, max_chars=max_chars
        )
        subtitles = text_utils.build_subtitle_lines(groups) if groups else text

        if code:
            origin = "detected" if result["detected"] else "manual"
            log(f"Generated {len(groups)} subtitle cues (language: {lang_tag(code)}, {origin}, pack: {result['pack']}).")
        else:
            log("No speech detected.")

        file_path = save_subtitle_file(groups, text, output_format, output_path or "")
        if file_path:
            log(f"Saved {output_format.upper()} -> {file_path}")

        unload_if_requested(unload_models, log)
        return (text, subtitles, file_path)


NODE_CLASS_MAPPINGS = {
    "AILab_TinyASRSubtitle": AILab_TinyASRSubtitle,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "AILab_TinyASRSubtitle": "Subtitle (TinyASR)",
}
