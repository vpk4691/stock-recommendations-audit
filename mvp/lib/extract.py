import re
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .tickers import TickerUniverse, find_tickers_in_text


MAX_ACTION_ENTITY_DISTANCE = 90

ACTION_PATTERNS = {
    "buy": re.compile(
        r"\b(?:buy|bought|buying|accumulate(?:d|s|ing)?|invest(?:ed|s|ing)?(?:\s+in)?|recommend(?:ed|s|ing)?|suggest(?:ed|s|ing)?|bullish(?:\s+on)?)\b",
        re.IGNORECASE,
    ),
    "hold": re.compile(
        r"\b(?:hold|holding|held|keep|keeping|retain(?:ed|s|ing)?)\b",
        re.IGNORECASE,
    ),
    "sell": re.compile(
        r"\b(?:sell|sold|selling|exit(?:ed|s|ing)?|avoid(?:ed|s|ing)?|bearish(?:\s+on)?|dump(?:ed|s|ing)?)\b",
        re.IGNORECASE,
    ),
}

NEGATED_OR_HYPOTHETICAL_RE = re.compile(
    r"(?:\b(?:not|never|no|don't|dont|won't|wont|wouldn't|wouldnt|didn't|didnt|can't|cant)\b|"
    r"\brefus(?:e|ed)\s+to\b|\btempted\s+to\b|\b(?:very\s+)?close\s+to\b|"
    r"\bbefore\s+i\b|\bif\s+i\b|\bi\s+don'?t\s+know\s+if\b|"
    r"\bwhich\s+stock\s+did\s+i\b)\W*(?:\w+\W*){0,4}$",
    re.IGNORECASE,
)

FIRST_PERSON_RE = re.compile(
    r"\b(?:i|i'm|i've|i'd|i'll|we|we're|we've|we'd|we'll|my|our)\b",
    re.IGNORECASE,
)
THIRD_PARTY_SUBJECT_RE = re.compile(
    r"\b(?:they|he|she|investors?|youtubers?|analysts?|people|channels?)\b",
    re.IGNORECASE,
)
HOST_RETURN_RE = re.compile(
    r"\b(?:next up|this concludes|so which stock did i buy|i play the skeptical part|"
    r"if you want to know more|back to|moving on)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Span:
    start: int
    end: int


@dataclass(frozen=True)
class ActionMention:
    action: str
    phrase: str
    span: Span


@dataclass(frozen=True)
class EntityMention:
    raw: str
    symbol: str
    span: Span


def _inside_embedded_clip(text: str, position: int) -> bool:
    lookback = text[max(0, position - 1_000) : position]
    marker = lookback.rfind(">>")
    if marker < 0:
        return False
    since_marker = lookback[marker + 2 :]
    return HOST_RETURN_RE.search(since_marker) is None


def _is_direct_speaker_claim(text: str, match) -> bool:
    lookback = text[max(0, match.start() - 120) : match.start()]
    clause = re.split(r"[.!?;]", lookback)[-1]
    lookahead = text[match.end() : match.end() + 35]
    phrase = match.group(0).lower()

    if re.match(r"\s+by\b", lookahead, re.IGNORECASE):
        return False
    if THIRD_PARTY_SUBJECT_RE.search(clause[-55:]):
        return False
    if re.search(r"\bstocks?\s+to\s*$", clause, re.IGNORECASE):
        return False

    # Keep attribution local to the action; an "I" in an earlier sentence fragment
    # must not turn a generic "most recommended stocks" heading into a personal call.
    first_person = FIRST_PERSON_RE.search(clause[-55:]) is not None
    explicit_rating = re.search(
        r"\b(?:it|this|that|[a-z][a-z0-9.-]*)\s+(?:is|looks)\s+(?:a\s+)?$",
        clause,
        re.IGNORECASE,
    ) is not None
    imperative = not re.search(r"\w", clause)

    if phrase.startswith(("recommend", "suggest", "bullish", "bearish", "invest")):
        return first_person
    return first_person or explicit_rating or imperative


def _is_retracted(text: str, action: ActionMention, entity: EntityMention) -> bool:
    end = max(action.span.end, entity.span.end)
    followup = text[end : end + 140]
    return re.search(
        r"\bbut\b.{0,70}\b(?:maybe|perhaps)\b.{0,50}"
        r"\b(?:wasn'?t|was\s+not|mistake|regret)\b",
        followup,
        re.IGNORECASE,
    ) is not None


def _build_transcript(segments):
    parts = []
    positions = []
    cursor = 0
    for segment in segments:
        if parts:
            cursor += 1
        start = cursor
        text = segment["text"]
        parts.append(text)
        cursor += len(text)
        positions.append((start, cursor, segment))
    return " ".join(parts), positions


def _find_actions(text: str) -> List[ActionMention]:
    actions = []
    for action, pattern in ACTION_PATTERNS.items():
        for match in pattern.finditer(text):
            lookback = text[max(0, match.start() - 70) : match.start()]
            # Negation applies within the current spoken clause, not to a later sentence.
            lookback = re.split(r"[.!?;]", lookback)[-1]
            lookahead = text[match.end() : match.end() + 30]
            if NEGATED_OR_HYPOTHETICAL_RE.search(lookback):
                continue
            if action == "buy" and re.match(r"\s+(?:the\s+)?next\b", lookahead, re.IGNORECASE):
                continue
            if not _is_direct_speaker_claim(text, match):
                continue
            if _inside_embedded_clip(text, match.start()):
                continue
            actions.append(
                ActionMention(action, match.group(0), Span(match.start(), match.end()))
            )
    return sorted(actions, key=lambda item: item.span.start)


def _find_entities(text: str, universe: TickerUniverse) -> List[EntityMention]:
    entities = []
    for raw, symbol in find_tickers_in_text(text, universe):
        flags = 0 if raw == symbol else re.IGNORECASE
        pattern = re.compile(r"\b" + re.escape(raw) + r"\b", flags)
        for match in pattern.finditer(text):
            entities.append(EntityMention(raw, symbol, Span(match.start(), match.end())))
    return sorted(entities, key=lambda item: item.span.start)


def _span_distance(left: Span, right: Span) -> int:
    if left.end < right.start:
        return right.start - left.end
    if right.end < left.start:
        return left.start - right.end
    return 0


def _timestamp_for_position(positions, position: int):
    for start, end, segment in positions:
        if start <= position <= end:
            return segment["start_ms"], segment["end_ms"]
    return 0, 0


def _evidence_snippet(text: str, action: ActionMention, entity: EntityMention) -> str:
    start = min(action.span.start, entity.span.start)
    end = max(action.span.end, entity.span.end)
    left = max(text.rfind(".", 0, start), text.rfind("?", 0, start), text.rfind("!", 0, start))
    left = 0 if left < 0 else left + 1
    right_candidates = [position for position in (
        text.find(".", end), text.find("?", end), text.find("!", end)
    ) if position >= 0]
    right = min(right_candidates) + 1 if right_candidates else len(text)

    if right - left > 320:
        padding = max(30, (300 - (end - start)) // 2)
        left = max(0, start - padding)
        right = min(len(text), end + padding)
    return text[left:right].strip()


def _candidate(action: ActionMention, entity: EntityMention, positions, text: str):
    distance = _span_distance(action.span, entity.span)
    start_ms, end_ms = _timestamp_for_position(
        positions, min(action.span.start, entity.span.start)
    )
    base_confidence = 0.95 if entity.raw == entity.symbol else 0.88
    confidence = max(0.5, base_confidence - distance / 1_000)
    return {
        "action": action.action,
        "raw_mention": entity.raw,
        "symbol": entity.symbol,
        "snippet": _evidence_snippet(text, action, entity),
        "start_ms": start_ms,
        "end_ms": end_ms,
        "confidence": confidence,
        "resolution_confidence": base_confidence,
        "distance": distance,
    }


def extract_recommendations(
    segments: List[Dict], universe: TickerUniverse
) -> Tuple[List[Dict], List[Dict]]:
    text, positions = _build_transcript(segments)
    actions = _find_actions(text)
    entities = _find_entities(text, universe)

    candidates = []
    for action in actions:
        nearby = [
            entity
            for entity in entities
            if _span_distance(action.span, entity.span) <= MAX_ACTION_ENTITY_DISTANCE
        ]
        if not nearby:
            continue
        entity = min(
            nearby,
            key=lambda item: (
                _span_distance(action.span, item.span),
                0 if item.span.start >= action.span.end else 1,
            ),
        )
        if _is_retracted(text, action, entity):
            continue
        candidates.append(_candidate(action, entity, positions, text))

    best_by_symbol_action = {}
    for item in candidates:
        key = (item["symbol"], item["action"])
        current = best_by_symbol_action.get(key)
        if current is None or item["distance"] < current["distance"]:
            best_by_symbol_action[key] = item

    by_symbol = {}
    for item in best_by_symbol_action.values():
        by_symbol.setdefault(item["symbol"], []).append(item)

    recommendations = []
    conflicts = []
    for symbol, items in sorted(by_symbol.items()):
        actions_for_symbol = {item["action"] for item in items}
        if "sell" in actions_for_symbol and actions_for_symbol.intersection({"buy", "hold"}):
            conflicts.append(
                {
                    "symbol": symbol,
                    "actions": sorted(actions_for_symbol),
                    "reason": "conflicting actions in the same video",
                }
            )
            continue

        preferred_action = "buy" if "buy" in actions_for_symbol else next(iter(actions_for_symbol))
        chosen = min(
            (item for item in items if item["action"] == preferred_action),
            key=lambda item: item["distance"],
        )
        chosen = {key: value for key, value in chosen.items() if key != "distance"}
        recommendations.append(chosen)

    return recommendations, conflicts
