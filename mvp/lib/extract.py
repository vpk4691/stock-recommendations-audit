import re
from typing import Dict, List

from .tickers import TickerUniverse, find_tickers_in_text

ACTION_KEYWORDS = {
    "buy": ["buy", "accumulate", "add", "long"],
    "hold": ["hold", "keep", "retain"],
    "sell": ["sell", "exit", "avoid", "short"],
}


def _detect_action(text: str) -> str:
    lowered = text.lower()
    for action, keywords in ACTION_KEYWORDS.items():
        for word in keywords:
            if re.search(rf"\b{re.escape(word)}\b", lowered):
                return action
    return ""


def extract_recommendations(segments: List[Dict], universe: TickerUniverse) -> List[Dict]:
    recommendations = []
    for seg in segments:
        action = _detect_action(seg["text"])
        if not action:
            continue

        entities = []
        for raw, symbol in find_tickers_in_text(seg["text"], universe):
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

        recommendations.append(
            {
                "action": action,
                "snippet": seg["text"],
                "start_ms": seg["start_ms"],
                "end_ms": seg["end_ms"],
                "entities": entities,
            }
        )

    return recommendations
