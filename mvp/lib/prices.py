import datetime as dt
import logging
import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

import yfinance as yf


DEFAULT_CACHE_MAX_AGE_DAYS = 7
DEFAULT_TRADING_DAY_GAP = 7


@dataclass(frozen=True)
class PricePoint:
    date: dt.date
    close: float


def yfinance_symbol(symbol: str) -> str:
    """Map a listing symbol to Yahoo's form: share classes use '-' (BRK.B -> BRK-B)."""
    return symbol.replace(".", "-")


def history_to_rows(history) -> List[Tuple[str, float]]:
    """Convert a yfinance history frame to (ISO date, close) rows, skipping unusable closes.

    SQLite stores NaN as NULL, so a NaN close must never reach the cache.
    """
    rows = []
    for index, row in history.iterrows():
        try:
            close = float(row.get("Close"))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(close):
            continue
        rows.append((index.date().isoformat(), close))
    return rows


def _fetch_yfinance(symbol: str) -> List[Tuple[str, float]]:
    try:
        history = yf.Ticker(yfinance_symbol(symbol)).history(period="2y", auto_adjust=True)
    except Exception as exc:
        logging.warning("Failed to fetch %s market data: %s", symbol, exc)
        return []

    rows = history_to_rows(history)
    if not rows:
        logging.warning("No usable market data returned for %s", symbol)
    return rows


def _latest_cached_date(conn, table: str, key_column: str, key):
    row = conn.execute(
        f"SELECT MAX(date) AS max_date FROM {table} WHERE {key_column} = ?",
        (key,),
    ).fetchone()
    if not row or not row["max_date"]:
        return None
    return dt.date.fromisoformat(row["max_date"])


def _cache_is_fresh(latest_date, max_age_days: int) -> bool:
    if latest_date is None:
        return False
    return latest_date >= dt.date.today() - dt.timedelta(days=max_age_days)


def ensure_prices(conn, ticker_id: int, symbol: str, max_age_days: int = DEFAULT_CACHE_MAX_AGE_DAYS) -> bool:
    latest = _latest_cached_date(conn, "prices_daily", "ticker_id", ticker_id)
    if _cache_is_fresh(latest, max_age_days):
        return False

    logging.info("Fetching market history for %s", symbol)
    rows = _fetch_yfinance(symbol)
    if not rows:
        return False

    conn.executemany(
        """
        INSERT INTO prices_daily (ticker_id, date, close, source)
        VALUES (?, ?, ?, 'yfinance')
        ON CONFLICT(ticker_id, date, source) DO UPDATE SET close = excluded.close
        """,
        [(ticker_id, date, close) for date, close in rows],
    )
    conn.commit()
    return True


def ensure_benchmark_prices(
    conn,
    benchmark: str,
    max_age_days: int = DEFAULT_CACHE_MAX_AGE_DAYS,
) -> bool:
    latest = _latest_cached_date(conn, "benchmarks_daily", "benchmark", benchmark)
    if _cache_is_fresh(latest, max_age_days):
        return False

    logging.info("Fetching benchmark history for %s", benchmark)
    rows = _fetch_yfinance(benchmark)
    if not rows:
        return False

    conn.executemany(
        """
        INSERT INTO benchmarks_daily (benchmark, date, close, source)
        VALUES (?, ?, ?, 'yfinance')
        ON CONFLICT(benchmark, date, source) DO UPDATE SET close = excluded.close
        """,
        [(benchmark, date, close) for date, close in rows],
    )
    conn.commit()
    return True


def _get_price_on_or_after(
    conn,
    table: str,
    key_column: str,
    key,
    target_date: dt.date,
    max_gap_days: int,
) -> Optional[PricePoint]:
    row = conn.execute(
        f"""
        SELECT date, close
        FROM {table}
        WHERE {key_column} = ? AND date >= ? AND close IS NOT NULL
        ORDER BY date ASC
        LIMIT 1
        """,
        (key, target_date.isoformat()),
    ).fetchone()
    if not row:
        return None

    actual_date = dt.date.fromisoformat(row["date"])
    if actual_date > target_date + dt.timedelta(days=max_gap_days):
        return None
    return PricePoint(date=actual_date, close=float(row["close"]))


def get_stock_price_on_or_after(
    conn,
    ticker_id: int,
    target_date: dt.date,
    max_gap_days: int = DEFAULT_TRADING_DAY_GAP,
) -> Optional[PricePoint]:
    return _get_price_on_or_after(
        conn,
        "prices_daily",
        "ticker_id",
        ticker_id,
        target_date,
        max_gap_days,
    )


def get_benchmark_price_on_or_after(
    conn,
    benchmark: str,
    target_date: dt.date,
    max_gap_days: int = DEFAULT_TRADING_DAY_GAP,
) -> Optional[PricePoint]:
    return _get_price_on_or_after(
        conn,
        "benchmarks_daily",
        "benchmark",
        benchmark,
        target_date,
        max_gap_days,
    )
