import html
import re
from typing import Dict, List


TIME_RE = re.compile(r"(\d{2}:\d{2}:\d{2}[.,]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[.,]\d{3})")
VTT_TAG_RE = re.compile(r"<[^>]+>")
TOKEN_RE = re.compile(r"\S+")


def _clean_caption_text(text: str) -> str:
    without_tags = VTT_TAG_RE.sub("", text)
    return " ".join(html.unescape(without_tags).split())


def _canonical_token(token: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", token.lower())


def _novel_suffix(previous_tokens, current_tokens):
    previous_canonical = [_canonical_token(token) for token in previous_tokens]
    current_canonical = [_canonical_token(token) for token in current_tokens]
    max_overlap = min(len(previous_tokens), len(current_tokens))
    for overlap in range(max_overlap, 0, -1):
        if previous_canonical[-overlap:] == current_canonical[:overlap]:
            return current_tokens[overlap:]
    return current_tokens


def _to_ms(timestamp: str) -> int:
    timestamp = timestamp.replace(",", ".")
    hours, minutes, rest = timestamp.split(":")
    seconds, milliseconds = rest.split(".")
    return (
        int(hours) * 3_600_000
        + int(minutes) * 60_000
        + int(seconds) * 1_000
        + int(milliseconds)
    )


def parse_vtt(text: str) -> List[Dict]:
    lines = [line.strip("\ufeff") for line in text.splitlines()]
    raw_segments = []
    index = 0

    while index < len(lines):
        line = lines[index].strip()
        if not line or line.startswith("WEBVTT") or line.startswith("NOTE"):
            index += 1
            continue

        match = TIME_RE.search(line)
        if not match:
            index += 1
            continue

        start_ms = _to_ms(match.group(1))
        end_ms = _to_ms(match.group(2))
        index += 1
        text_lines = []
        while index < len(lines) and lines[index].strip():
            text_lines.append(lines[index].strip())
            index += 1

        caption_text = _clean_caption_text(" ".join(text_lines))
        if caption_text:
            raw_segments.append(
                {"start_ms": start_ms, "end_ms": end_ms, "text": caption_text}
            )

    segments = []
    prior_tokens = []
    for segment in raw_segments:
        current_tokens = TOKEN_RE.findall(segment["text"])
        novel_tokens = _novel_suffix(prior_tokens, current_tokens)
        prior_tokens = current_tokens
        if not novel_tokens:
            continue
        segments.append(
            {
                "start_ms": segment["start_ms"],
                "end_ms": segment["end_ms"],
                "text": " ".join(novel_tokens),
            }
        )
    return segments
