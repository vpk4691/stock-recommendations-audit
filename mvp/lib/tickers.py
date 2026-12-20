import csv
import re
from pathlib import Path
from typing import List, Tuple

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

# Explicit aliases are safer than accepting every first word of a legal company name.
ALIASES = {
    "amazon": "AMZN",
    "aws": "AMZN",
    "facebook": "META",
    "google": "GOOGL",
    "palantir": "PLTR",
    "uber": "UBER",
}


class TickerUniverse:
    def __init__(self, tickers: List[dict]):
        self.tickers = tickers
        self.symbols = {ticker["symbol"] for ticker in tickers}
        self.name_index = {}
        self.word_index = {}
        self._build_indexes()

    def _build_indexes(self):
        for ticker in self.tickers:
            normalized_name = normalize_company_name(ticker["name"])
            if not normalized_name:
                continue
            self.name_index[normalized_name] = ticker["symbol"]

            words = normalized_name.split()
            if not words:
                continue
            self.word_index.setdefault(words[0], []).append(
                (normalized_name, ticker["symbol"])
            )

        for alias, symbol in ALIASES.items():
            if symbol in self.symbols:
                self.name_index[alias] = symbol
                self.word_index.setdefault(alias, []).append((alias, symbol))


def normalize_company_name(name: str) -> str:
    text = normalize_text(name)
    words = [word for word in text.split() if word not in GENERIC_WORDS]
    return " ".join(words)


def load_tickers(csv_path: str) -> List[dict]:
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Ticker file not found: {csv_path}")

    with path.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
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


def find_tickers_in_text(
    text: str, universe: TickerUniverse
) -> List[Tuple[str, str]]:
    results = []
    normalized_text = normalize_text(text)

    for symbol in re.findall(r"\b[A-Z]{1,5}\b", text):
        if symbol in universe.symbols:
            results.append((symbol, symbol))

    for word in set(normalized_text.split()):
        if word not in universe.word_index:
            continue
        for normalized_name, symbol in universe.word_index[word]:
            pattern = r"\b" + re.escape(normalized_name) + r"\b"
            if re.search(pattern, normalized_text):
                results.append((normalized_name, symbol))

    seen = set()
    deduplicated = []
    for raw, symbol in results:
        key = (raw, symbol)
        if key in seen:
            continue
        seen.add(key)
        deduplicated.append((raw, symbol))
    return deduplicated
