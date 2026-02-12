import re
from typing import Dict, List

from .tickers import TickerUniverse, find_tickers_in_text

ACTION_KEYWORDS = {
    "buy": [
        "buy", "accumulate", "long", "pick", "invest in", "bullish",
        "favorite", "top stock", "my list", "recommend", "upside",
        "next is", "happens to be", "moving on to",
    ],
    "hold": ["hold", "keep", "retain"],
    "sell": ["sell", "exit", "avoid", "short", "bearish", "dump"],
}

# Window size: merge this many adjacent segments for context
WINDOW_SIZE = 8

# Minimum symbol length for direct ticker symbol matching (avoids T, V, A false positives)
MIN_SYMBOL_LEN = 2


def _detect_action(text: str) -> str:
    lowered = text.lower()
    for action, keywords in ACTION_KEYWORDS.items():
        for word in keywords:
            if re.search(rf"\b{re.escape(word)}\b", lowered):
                return action
    return ""


def _merge_segments(segments: List[Dict], window_size: int) -> List[Dict]:
    """Create sliding windows of adjacent segments for broader context matching."""
    if not segments:
        return []

    windows = []
    for i in range(len(segments)):
        end = min(i + window_size, len(segments))
        window_segs = segments[i:end]
        merged_text = " ".join(seg["text"] for seg in window_segs)
        windows.append(
            {
                "text": merged_text,
                "start_ms": window_segs[0]["start_ms"],
                "end_ms": window_segs[-1]["end_ms"],
            }
        )
    return windows


def extract_recommendations(segments: List[Dict], universe: TickerUniverse) -> List[Dict]:
    windows = _merge_segments(segments, WINDOW_SIZE)
    recommendations = []
    seen = set()

    for win in windows:
        action = _detect_action(win["text"])
        if not action:
            continue

        entities = []
        for raw, symbol in find_tickers_in_text(win["text"], universe):
            # Skip short ticker symbols matched directly (e.g., T, V, A) to reduce false positives.
            # Name-based matches (raw != symbol) are kept regardless of length.
            if raw == symbol and len(symbol) < MIN_SYMBOL_LEN:
                continue
            confidence = 0.8 if raw == symbol else 0.6
            entities.append(
                {
                    "raw": raw,
                    "symbol": symbol,
                    "confidence": confidence,
                }
            )

        if not entities:
            continue

        # De-duplicate: same action + symbol combo only counted once per video
        for entity in entities:
            key = (action, entity["symbol"])
            if key in seen:
                continue
            seen.add(key)

            # Trim snippet to ~200 chars for readability
            snippet = win["text"][:200]

            recommendations.append(
                {
                    "action": action,
                    "snippet": snippet,
                    "start_ms": win["start_ms"],
                    "end_ms": win["end_ms"],
                    "entities": [entity],
                }
            )

    return recommendations
