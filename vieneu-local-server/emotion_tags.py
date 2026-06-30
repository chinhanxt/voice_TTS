import re


SUPPORTED_STYLE_TAGS = {
    "[natural]": {
        "label": "Tự nhiên",
        "emotion": "natural",
        "supported": True,
        "type": "style",
    },
    "[storytelling]": {
        "label": "Kể chuyện",
        "emotion": "storytelling",
        "supported": True,
        "type": "style",
    },
}

FUTURE_EMOTION_TAGS = {
    "[laugh]": "Cười",
    "[chuckle]": "Cười khẽ",
    "[gasp]": "Giật mình",
    "[cough]": "Ho",
    "[sigh]": "Thở dài",
    "[groan]": "Rên nhẹ",
    "[sniff]": "Khịt mũi",
    "[shush]": "Suỵt",
    "[clear throat]": "Hắng giọng",
    "[cười]": "Cười",
    "[thở dài]": "Thở dài",
    "[hắng giọng]": "Hắng giọng",
}

STYLE_TAG_RE = re.compile(r"^\s*(\[(?:natural|storytelling)\])\s*", re.IGNORECASE)
BRACKET_TAG_RE = re.compile(r"\[[^\]]+\]")


def catalog():
    items = []
    for tag, meta in SUPPORTED_STYLE_TAGS.items():
        items.append({"tag": tag, **meta})
    for tag, label in FUTURE_EMOTION_TAGS.items():
        items.append(
            {
                "tag": tag,
                "label": label,
                "emotion": None,
                "supported": False,
                "type": "effect",
            }
        )
    return items


def parse_style_segments(text: str):
    segments = []
    current_emotion = "natural"
    current_lines = []

    def flush():
        nonlocal current_lines
        segment_text = "\n".join(line for line in current_lines).strip()
        if segment_text:
            segments.append({"emotion": current_emotion, "text": segment_text})
        current_lines = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = STYLE_TAG_RE.match(line)
        if match:
            flush()
            tag = match.group(1).lower()
            current_emotion = SUPPORTED_STYLE_TAGS[tag]["emotion"]
            line = line[match.end():].strip()
            if not line:
                continue
        current_lines.append(line)

    flush()
    return segments or [{"emotion": "natural", "text": text.strip()}]


def strip_unsupported_tags(text: str):
    warnings = []

    def replace(match):
        tag = match.group(0)
        normalized = tag.lower()
        if normalized in SUPPORTED_STYLE_TAGS:
            return tag
        if normalized in FUTURE_EMOTION_TAGS:
            warnings.append(f"Tag {tag} chưa được VieNeu hỗ trợ nên đã bỏ qua.")
            return ""
        return tag

    cleaned = BRACKET_TAG_RE.sub(replace, text)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\s+([,.!?;:])", r"\1", cleaned)
    return cleaned.strip(), warnings
