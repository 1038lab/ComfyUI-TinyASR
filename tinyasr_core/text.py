from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional

SENTENCE_END_RE = re.compile(r"[.!?。？！।۔…][\"»”’')\]]*$")
CLAUSE_END_RE = re.compile(r"[,;:，；：、—–-][\"»”’')\]]*$")
CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]")
NO_SPACE_SPLIT_RE = re.compile(
    r"[^\u3001\u3002\uff0c\uff01\uff1f]+[\u3001\u3002\uff0c\uff01\uff1f]*|[\u3001\u3002\uff0c\uff01\uff1f]+"
)

SPLIT_MODES = [
    "split_by_punctuation_or_pause_or_length",
    "split_by_punctuation_or_pause",
    "split_by_punctuation_or_length",
    "split_by_punctuation",
    "split_by_pause",
    "split_by_length",
]


def is_break(word: Dict) -> bool:
    text = str(word.get("text", ""))
    return "\n" in text and text.strip("\n") == ""


def clean_text(text: str) -> str:
    return re.sub(r"([。！？])\.$", r"\1", str(text))


def join_plain(words: Iterable[Dict]) -> str:
    parts: List[str] = []
    prev: Optional[Dict] = None
    for w in words:
        text = str(w.get("text", ""))
        if is_break(w):
            parts.append(text)
            prev = w
            continue
        if prev is not None and not w.get("join") and not is_break(prev):
            parts.append(" ")
        parts.append(text)
        prev = w
    return "".join(parts)


def word_pieces(word: Dict) -> List[Dict]:
    text = clean_text(word.get("text", ""))
    if len(text) < 24:
        return [dict(word, text=text)]
    try:
        start = float(word.get("start", 0.0) or 0.0)
        end = max(start, float(word.get("end", start) or start))
    except (TypeError, ValueError):
        start = end = 0.0

    parts: List[str] = []
    for chunk in NO_SPACE_SPLIT_RE.findall(text):
        if not chunk:
            continue
        n = max(1, -(-len(chunk) // 42))
        k = -(-len(chunk) // n)
        parts.extend(chunk[i * k : (i + 1) * k] for i in range(n))
    if not parts:
        return [dict(word, text=text, start=start, end=end)]
    per = (end - start) / max(1, len(text))
    t = start
    pieces: List[Dict] = []
    for i, part in enumerate(parts):
        piece = {"text": part, "start": t, "end": t + per * len(part)}
        if i == 0 and word.get("join"):
            piece["join"] = True
        elif i > 0:
            piece["join"] = True
        pieces.append(piece)
        t += per * len(part)
    return pieces


def group_words(
    words: Iterable[Dict],
    split_mode: str = "split_by_punctuation_or_pause_or_length",
    max_gap_sec: float = 0.6,
    max_chars: int = 80,
) -> List[Dict]:
    mode = split_mode or "split_by_punctuation_or_pause_or_length"
    split_punct = "punctuation" in mode
    split_pause = "pause" in mode
    split_length = "length" in mode
    max_gap = max(0.0, float(max_gap_sec or 0.0))
    limit = int(max_chars or 0)

    flat: List[Dict] = []
    for raw in words:
        if is_break(raw):
            flat.append({"break": True})
            continue
        flat.extend(word_pieces(raw))

    groups: List[Dict] = []
    cur: Optional[Dict] = None

    def flush() -> None:
        nonlocal cur
        if cur is not None:
            cur["text"] = cur["text"].strip()
            if cur["text"]:
                groups.append(cur)
            cur = None

    for idx, w in enumerate(flat):
        if w.get("break"):
            flush()
            continue
        text = str(w.get("text", "")).strip()
        if not text:
            continue
        try:
            start = float(w.get("start", 0.0) or 0.0)
            end = max(start, float(w.get("end", start) or start))
        except (TypeError, ValueError):
            start = end = 0.0

        if cur is None:
            cur = {"start": start, "end": end, "text": text}
            continue

        gap = start - cur["end"]
        too_far = gap > max_gap
        cur_has_sentence = bool(SENTENCE_END_RE.search(cur["text"]))
        cur_has_clause = bool(CLAUSE_END_RE.search(cur["text"]))
        sep = "" if w.get("join") else " "
        projected = cur["text"] + sep + text
        cur_cjk = bool(CJK_RE.search(cur["text"]))
        min_clause = 10 if cur_cjk else 20

        sentence_soon = bool(SENTENCE_END_RE.search(text))
        clause_soon = bool(SENTENCE_END_RE.search(text) or CLAUSE_END_RE.search(text))
        if not sentence_soon:
            for nxt in flat[idx + 1 : idx + 4]:
                if nxt.get("break"):
                    sentence_soon = True
                    break
                nxt_text = str(nxt.get("text", "")).strip()
                if SENTENCE_END_RE.search(nxt_text):
                    sentence_soon = True
                    break
        if not clause_soon:
            for nxt in flat[idx + 1 : idx + 3]:
                if nxt.get("break"):
                    clause_soon = True
                    break
                nxt_text = str(nxt.get("text", "")).strip()
                if SENTENCE_END_RE.search(nxt_text) or CLAUSE_END_RE.search(nxt_text):
                    clause_soon = True
                    break

        too_long = False
        if limit > 0 and len(projected) > limit:
            effective_limit = int(limit * 1.25) if (sentence_soon or clause_soon or cur_has_clause) else limit
            if len(projected) > effective_limit:
                if not sentence_soon:
                    too_long = True
                elif len(projected) > int(limit * 1.6):
                    too_long = True

        should_split = False
        if split_punct:
            if cur_has_sentence:
                should_split = True
            elif cur_has_clause and (len(cur["text"]) >= min_clause or too_long):
                should_split = True
        if split_pause and too_far:
            should_split = True
        if split_length and too_long and not should_split:
            should_split = True

        if should_split:
            flush()
            cur = {"start": start, "end": end, "text": text}
        else:
            cur["text"] = projected
            cur["end"] = max(cur["end"], end)

    flush()
    return groups


def format_srt_time(seconds: float) -> str:
    ms = max(0, int(round(float(seconds) * 1000)))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_srt(groups: List[Dict]) -> str:
    if not groups:
        return ""
    lines: List[str] = []
    for i, g in enumerate(groups):
        start = max(0.0, float(g.get("start", 0.0)))
        end = max(start + 0.2, float(g.get("end", start)))
        if i + 1 < len(groups):
            nxt = float(groups[i + 1].get("start", end))
            if nxt > start:
                end = max(start + 0.05, min(end, nxt))
        lines.append(str(i + 1))
        lines.append(f"{format_srt_time(start)} --> {format_srt_time(end)}")
        lines.append(str(g.get("text", "")))
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def build_subtitle_lines(groups: List[Dict]) -> str:
    return "\n".join(f"{float(g['start']):.2f}-{float(g['end']):.2f}: {g['text']}" for g in groups)
