import re
from typing import List, Dict

TIME_RE = re.compile(r"(\d{2}:\d{2}:\d{2}[.,]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[.,]\d{3})")
VTT_TAG_RE = re.compile(r"<[^>]+>")


def _strip_vtt_tags(text: str) -> str:
    """Remove inline VTT tags like <c>, </c>, <00:03:14.959>, etc."""
    return VTT_TAG_RE.sub("", text).strip()


def _to_ms(ts: str) -> int:
    ts = ts.replace(",", ".")
    hh, mm, rest = ts.split(":")
    ss, ms = rest.split(".")
    total_ms = (
        int(hh) * 3600 * 1000
        + int(mm) * 60 * 1000
        + int(ss) * 1000
        + int(ms)
    )
    return total_ms


def parse_vtt(text: str) -> List[Dict]:
    lines = [line.strip("\ufeff") for line in text.splitlines()]
    segments = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.startswith("WEBVTT") or line.startswith("NOTE"):
            i += 1
            continue

        match = TIME_RE.search(line)
        if match:
            start_ms = _to_ms(match.group(1))
            end_ms = _to_ms(match.group(2))
            i += 1
            text_lines = []
            while i < len(lines) and lines[i].strip() != "":
                text_lines.append(lines[i].strip())
                i += 1
            caption_text = _strip_vtt_tags(" ".join(text_lines)).strip()
            if caption_text:
                segments.append(
                    {
                        "start_ms": start_ms,
                        "end_ms": end_ms,
                        "text": caption_text,
                    }
                )
        else:
            i += 1
    return segments
