import csv
import re
from pathlib import Path
from typing import List, Tuple

from .utils import normalize_text


# One-letter symbols collide with ordinary words ("A lot of people"), so a bare
# symbol needs at least two letters to count as a ticker mention.
MIN_BARE_SYMBOL_LENGTH = 2
MAX_BARE_SYMBOL_LENGTH = 5
# A capital-letter token glued to "-", "&" or an apostrophe belongs to another word
# (T-Mobile, AT&T, O'Reilly). A trailing apostrophe stays allowed for possessives
# such as "NVDA's".
SYMBOL_PREFIX = r"(?<![\w&'’-])"
SYMBOL_SUFFIX = r"(?![\w&-])"
BARE_SYMBOL_RE = re.compile(
    SYMBOL_PREFIX
    + rf"[A-Z]{{{MIN_BARE_SYMBOL_LENGTH},{MAX_BARE_SYMBOL_LENGTH}}}"
    + SYMBOL_SUFFIX
)
# Between multi-letter name words any punctuation or spacing is accepted
# ("Coca-Cola", "Procter & Gamble").
NAME_WORD_SEPARATOR = r"[^a-z0-9]+"
# One-letter name words only exist because punctuation split the name
# ("McDonald's", "AT&T", "A. O. Smith"), so the text must have punctuation there
# too; otherwise "at T-Mobile" would read as AT&T.
NAME_INITIAL_SEPARATOR = r"\s*[^\w\s]+\s*"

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


def _name_pattern(normalized_name: str) -> re.Pattern:
    words = normalized_name.split()
    parts = [re.escape(words[0])]
    for previous_word, word in zip(words, words[1:]):
        is_initial = len(previous_word) == 1 or len(word) == 1
        separator = NAME_INITIAL_SEPARATOR if is_initial else NAME_WORD_SEPARATOR
        parts.append(separator + re.escape(word))
    return re.compile(r"\b" + "".join(parts) + r"\b", re.IGNORECASE)


def mention_pattern(raw: str, symbol: str) -> re.Pattern:
    """Return a regex that locates a find_tickers_in_text match in the original text.

    Names are found in normalized text, where punctuation became spaces, so the
    pattern must accept that punctuation back ("mcdonald s" -> "McDonald's").
    """
    if raw == symbol:
        return re.compile(SYMBOL_PREFIX + re.escape(symbol) + SYMBOL_SUFFIX)
    return _name_pattern(raw)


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

    for symbol in BARE_SYMBOL_RE.findall(text):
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
