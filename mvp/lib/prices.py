import logging
import time
from typing import Dict, Optional

import requests

ALPHAVANTAGE_URL = "https://www.alphavantage.co/query"


def _fetch_time_series(symbol: str, api_key: str) -> Dict[str, float]:
    params = {
        "function": "TIME_SERIES_DAILY_ADJUSTED",
        "symbol": symbol,
        "apikey": api_key,
        "outputsize": "full",
    }
    resp = requests.get(ALPHAVANTAGE_URL, params=params, timeout=30)
    resp.raise_for_status()
    payload = resp.json()

    if "Note" in payload:
        raise RuntimeError(payload["Note"])
    if "Error Message" in payload:
        raise RuntimeError(payload["Error Message"])

    series = payload.get("Time Series (Daily)", {})
    data = {}
    for date_str, values in series.items():
        close = values.get("5. adjusted close") or values.get("4. close")
        if close is None:
            continue
        data[date_str] = float(close)
    return data


def _store_prices(conn, ticker_id: int, data: Dict[str, float], source: str):
    cursor = conn.cursor()
    cursor.executemany(
        """
        INSERT OR IGNORE INTO prices_daily (ticker_id, date, close, source)
        VALUES (?, ?, ?, ?)
        """,
        [(ticker_id, date, close, source) for date, close in data.items()],
    )
    conn.commit()


def _store_benchmark(conn, benchmark: str, data: Dict[str, float], source: str):
    cursor = conn.cursor()
    cursor.executemany(
        """
        INSERT OR IGNORE INTO benchmarks_daily (benchmark, date, close, source)
        VALUES (?, ?, ?, ?)
        """,
        [(benchmark, date, close, source) for date, close in data.items()],
    )
    conn.commit()


def ensure_prices(conn, ticker_id: int, symbol: str, api_key: str, rate_limit_sleep: int = 12):
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM prices_daily WHERE ticker_id = ? LIMIT 1", (ticker_id,))
    if cursor.fetchone():
        return

    logging.info("Fetching price history for %s", symbol)
    data = _fetch_time_series(symbol, api_key)
    _store_prices(conn, ticker_id, data, "alphavantage")
    # Alpha Vantage free tier limit ~5 requests/minute
    time.sleep(rate_limit_sleep)


def ensure_benchmark(conn, benchmark: str, api_key: str, rate_limit_sleep: int = 12):
    cursor = conn.cursor()
    cursor.execute(
        "SELECT 1 FROM benchmarks_daily WHERE benchmark = ? LIMIT 1", (benchmark,)
    )
    if cursor.fetchone():
        return

    logging.info("Fetching benchmark history for %s", benchmark)
    data = _fetch_time_series(benchmark, api_key)
    _store_benchmark(conn, benchmark, data, "alphavantage")
    time.sleep(rate_limit_sleep)


def _get_price_on_or_before(conn, table: str, key_field: str, key_value: str, date: str) -> Optional[float]:
    cursor = conn.cursor()
    cursor.execute(
        f"""
        SELECT close FROM {table}
        WHERE {key_field} = ? AND date <= ?
        ORDER BY date DESC
        LIMIT 1
        """,
        (key_value, date),
    )
    row = cursor.fetchone()
    return float(row[0]) if row else None


def get_stock_price(conn, ticker_id: int, date: str) -> Optional[float]:
    return _get_price_on_or_before(conn, "prices_daily", "ticker_id", ticker_id, date)


def get_benchmark_price(conn, benchmark: str, date: str) -> Optional[float]:
    return _get_price_on_or_before(conn, "benchmarks_daily", "benchmark", benchmark, date)
