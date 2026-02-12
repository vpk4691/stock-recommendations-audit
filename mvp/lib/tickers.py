import csv
import re
from pathlib import Path
from typing import Dict, List, Tuple

from .utils import normalize_text

GENERIC_WORDS = {
    "inc",
    "incorporated",
    "corp",
    "corporation",
    "co",
    "company",
    "ltd",
    "limited",
    "plc",
    "group",
    "holdings",
    "class",
    "the",
}

# Common aliases for companies whose official names differ from colloquial usage
ALIASES = {
    "google": "GOOGL",
    "facebook": "META",
    "aws": "AMZN",
}


class TickerUniverse:
    def __init__(self, tickers: List[dict]):
        self.tickers = tickers
        self.symbols = {t["symbol"] for t in tickers}
        self.name_index = {}
        self.word_index = {}
        self._build_indexes()

    def _build_indexes(self):
        for t in self.tickers:
            name_norm = normalize_company_name(t["name"])
            if not name_norm:
                continue
            self.name_index[name_norm] = t["symbol"]

            words = name_norm.split()
            if not words:
                continue
            first_word = words[0]
            self.word_index.setdefault(first_word, []).append((name_norm, t["symbol"]))

        # Add common aliases
        for alias, symbol in ALIASES.items():
            if symbol in self.symbols:
                self.name_index[alias] = symbol
                self.word_index.setdefault(alias, []).append((alias, symbol))



def normalize_company_name(name: str) -> str:
    text = normalize_text(name)
    words = [w for w in text.split() if w not in GENERIC_WORDS]
    return " ".join(words)


def load_tickers(csv_path: str) -> List[dict]:
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Ticker file not found: {csv_path}")

    with path.open("r", newline="") as f:
        reader = csv.DictReader(f)
        return [
            {
                "symbol": row["symbol"].strip(),
                "name": row["name"].strip(),
                "exchange": row.get("exchange", "").strip(),
                "market": row.get("market", "US").strip() or "US",
            }
            for row in reader
            if row.get("symbol") and row.get("name")
        ]


def find_tickers_in_text(text: str, universe: TickerUniverse) -> List[Tuple[str, str]]:
    results = []
    text_norm = normalize_text(text)

    # Direct ticker symbols (e.g., AAPL)
    symbol_matches = re.findall(r"\b[A-Z]{1,5}\b", text)
    for sym in symbol_matches:
        if sym in universe.symbols:
            results.append((sym, sym))

    # Company name matches (use word-boundary regex to avoid substring false positives)
    words = set(text_norm.split())
    for word in words:
        if word not in universe.word_index:
            continue
        for name_norm, symbol in universe.word_index[word]:
            pattern = r"\b" + re.escape(name_norm) + r"\b"
            if re.search(pattern, text_norm):
                results.append((name_norm, symbol))

    # De-duplicate
    seen = set()
    deduped = []
    for raw, symbol in results:
        key = (raw, symbol)
        if key in seen:
            continue
        seen.add(key)
        deduped.append((raw, symbol))

    return deduped
