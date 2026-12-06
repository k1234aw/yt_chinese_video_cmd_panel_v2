from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import html, re, textwrap
from typing import Iterable

@dataclass
class Cue:
    start: float
    end: float
    text: str

_TS_RE = re.compile(r"(?P<h>\d{1,2}):(?P<m>\d{2}):(?P<s>\d{2})[,.](?P<ms>\d{3})")

def parse_ts(value: str) -> float:
    m = _TS_RE.search(value.strip())
    if not m:
        raise ValueError(f"Invalid SRT timestamp: {value!r}")
    return int(m.group("h"))*3600 + int(m.group("m"))*60 + int(m.group("s")) + int(m.group("ms"))/1000

def format_ts(value: float) -> str:
    ms = max(0, int(round(value*1000)))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1_000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def clean_markup(text: str) -> str:
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("\ufeff", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", " ", text)
    return text.strip()

def read_srt(path) -> list[Cue]:
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    blocks = re.split(r"\r?\n\s*\r?\n", raw.strip())
    cues = []
    for block in blocks:
        lines = [x.rstrip("\r") for x in block.splitlines()]
        time_idx = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if time_idx is None:
            continue
        left, right = [x.strip() for x in lines[time_idx].split("-->", 1)]
        text = clean_markup("\n".join(lines[time_idx+1:]))
        if not text:
            continue
        try:
            start, end = parse_ts(left), parse_ts(right)
        except ValueError:
            continue
        if end <= start:
            end = start + 0.15
        cues.append(Cue(start, end, text))
    cues.sort(key=lambda c: (c.start, c.end))
    return cues

def _tokens(text):
    return re.findall(r"\S+", text.strip())

def remove_leading_word_overlap(previous, current, max_words=12):
    prev, cur = _tokens(previous), _tokens(current)
    limit = min(len(prev), len(cur), max_words)
    for n in range(limit, 0, -1):
        if [x.casefold() for x in prev[-n:]] == [x.casefold() for x in cur[:n]]:
            return " ".join(cur[n:]).strip()
    return current.strip()

def _ends_sentence(text):
    return bool(re.search(r'[.!?]["\')\]]?$', text.strip()))

def _join(a, b):
    if not a: return b.strip()
    if not b: return a.strip()
    if a.endswith(("-", "—", "/")):
        return a.rstrip() + b.lstrip()
    return a.rstrip() + " " + b.lstrip()

def _wrap(text, width):
    if width <= 0: return text
    return "\n".join(textwrap.wrap(text, width=width, break_long_words=False, break_on_hyphens=False))

def clamp_overlaps(cues: Iterable[Cue], gap=0.01):
    result = [Cue(c.start, c.end, c.text) for c in cues]
    for i in range(len(result)-1):
        if result[i].end >= result[i+1].start:
            result[i].end = max(result[i].start + 0.08, result[i+1].start - gap)
    return [c for c in result if c.end > c.start]

def clean_and_merge(cues: Iterable[Cue], max_chars=92, max_duration=6.5, hard_gap=0.8, wrap_width=46):
    source = [Cue(c.start, c.end, clean_markup(c.text)) for c in cues if clean_markup(c.text)]
    if not source:
        return []

    normalized = []
    for cue in source:
        if normalized and cue.text.casefold() == normalized[-1].text.casefold():
            normalized[-1].end = max(normalized[-1].end, cue.end)
            continue
        if normalized:
            reduced = remove_leading_word_overlap(normalized[-1].text, cue.text)
            if not reduced:
                normalized[-1].end = max(normalized[-1].end, cue.end)
                continue
            cue = Cue(cue.start, cue.end, reduced)
        normalized.append(cue)

    merged = []
    start, end, text = normalized[0].start, normalized[0].end, normalized[0].text
    prev = normalized[0]

    def flush():
        if text.strip():
            merged.append(Cue(start, max(end, start+0.15), _wrap(text.strip(), wrap_width)))

    for cue in normalized[1:]:
        candidate = _join(text, cue.text)
        actual_pause = cue.start - prev.end > hard_gap
        too_long = len(candidate.replace("\n", " ")) > max_chars
        too_long_time = max(end, cue.end) - start > max_duration
        sentence_break = _ends_sentence(text) and len(text) >= 28

        if actual_pause or too_long or too_long_time or sentence_break:
            flush()
            start, end, text = cue.start, cue.end, cue.text
        else:
            end = max(end, cue.end)
            text = candidate
        prev = cue

    flush()
    return clamp_overlaps(merged, gap=0.02)

def write_srt(cues: Iterable[Cue], path):
    lines = []
    for i, cue in enumerate(cues, 1):
        lines += [str(i), f"{format_ts(cue.start)} --> {format_ts(cue.end)}", cue.text.strip(), ""]
    Path(path).write_text("\n".join(lines), encoding="utf-8-sig")

def count_overlaps(cues: Iterable[Cue]) -> int:
    seq = list(cues)
    return sum(1 for a,b in zip(seq, seq[1:]) if a.end > b.start)
