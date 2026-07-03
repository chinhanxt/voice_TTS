from __future__ import annotations

import re
from typing import List

import numpy as np


SENTENCE_END_RE = re.compile(r"[.!?。！？](?:\s|$)")
CLAUSE_BOUNDARY_RE = re.compile(r"[;:,\u2014](?:\s|$)")
PAUSE_RE = re.compile(r"^\s*\[(?:pause|nghỉ)\s*:?\s*([0-9]+(?:\.[0-9]+)?)s?\]\s*$", re.IGNORECASE)
INLINE_PAUSE_RE = re.compile(r"\[(?:pause|nghỉ)\s*:?\s*([0-9]+(?:\.[0-9]+)?)s?\]", re.IGNORECASE)
SPEAKER_RE = re.compile(r"^\s*([^:\n]{1,80})\s*:\s*(.+?)\s*$")


def split_text_into_natural_chunks(text: str, max_chars: int = 800) -> List[str]:
    text = text.strip()
    if not text:
        return []
    max_chars = max(20, int(max_chars))
    if len(text) <= max_chars:
        return [text]

    chunks: list[str] = []
    remaining = text
    while remaining:
        remaining = remaining.lstrip()
        if not remaining:
            break
        if len(remaining) <= max_chars:
            chunks.append(remaining)
            break

        window = remaining[:max_chars]
        split_pos = _last_boundary(window, SENTENCE_END_RE)
        if split_pos == -1:
            split_pos = _last_boundary(window, CLAUSE_BOUNDARY_RE)
        if split_pos == -1:
            split_pos = window.rfind(" ")
        if split_pos == -1:
            split_pos = max_chars - 1

        chunk = remaining[: split_pos + 1].strip()
        if chunk:
            chunks.append(chunk)
        remaining = remaining[split_pos + 1 :]
    return chunks


def _last_boundary(text: str, pattern: re.Pattern) -> int:
    best = -1
    for match in pattern.finditer(text):
        best = match.start()
    return best


def concatenate_audio_chunks(chunks: list[np.ndarray], sample_rate: int, crossfade_ms: int = 50) -> np.ndarray:
    usable = [np.asarray(chunk, dtype=np.float32).squeeze() for chunk in chunks if len(chunk)]
    if not usable:
        return np.array([], dtype=np.float32)
    if len(usable) == 1:
        return usable[0]

    crossfade_samples = max(0, int(sample_rate * crossfade_ms / 1000))
    result = np.array(usable[0], dtype=np.float32, copy=True)
    for chunk in usable[1:]:
        overlap = min(crossfade_samples, len(result), len(chunk))
        if overlap > 0:
            fade_out = np.linspace(1.0, 0.0, overlap, dtype=np.float32)
            fade_in = np.linspace(0.0, 1.0, overlap, dtype=np.float32)
            blended = result[-overlap:] * fade_out + chunk[:overlap] * fade_in
            result = np.concatenate([result[:-overlap], blended, chunk[overlap:]])
        else:
            result = np.concatenate([result, chunk])
    return result.astype(np.float32)


def split_text_by_pause_markers(text: str) -> list[dict]:
    items: list[dict] = []
    cursor = 0
    for match in INLINE_PAUSE_RE.finditer(text):
        before = text[cursor : match.start()].strip()
        if before:
            items.append({"type": "speech", "text": before})
        seconds = max(0.0, min(10.0, float(match.group(1))))
        items.append({"type": "pause", "seconds": seconds})
        cursor = match.end()
    after = text[cursor:].strip()
    if after:
        items.append({"type": "speech", "text": after})
    return items or ([{"type": "speech", "text": text.strip()}] if text.strip() else [])


def parse_podcast_script(script: str) -> list[dict]:
    items: list[dict] = []
    current_speech: dict | None = None

    def flush_current():
        nonlocal current_speech
        if current_speech and current_speech["text"].strip():
            current_speech["text"] = current_speech["text"].strip()
            items.append(current_speech)
        current_speech = None

    for raw_line in script.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        pause_match = PAUSE_RE.match(line)
        if pause_match:
            flush_current()
            seconds = max(0.0, min(10.0, float(pause_match.group(1))))
            items.append({"type": "pause", "seconds": seconds})
            continue

        speaker_match = SPEAKER_RE.match(line)
        if speaker_match:
            flush_current()
            current_speech = {
                "type": "speech",
                "speaker": speaker_match.group(1).strip(),
                "text": speaker_match.group(2).strip(),
            }
            continue

        if current_speech:
            current_speech["text"] = f"{current_speech['text']}\n{line}"

    flush_current()
    return items
