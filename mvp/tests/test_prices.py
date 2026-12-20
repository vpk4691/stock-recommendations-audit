import datetime as dt
import sqlite3
import unittest

import pandas as pd

from lib.prices import (
    get_benchmark_price_on_or_after,
    get_stock_price_on_or_after,
    history_to_rows,
    yfinance_symbol,
)


class TradingDateTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE prices_daily (
                ticker_id INTEGER, date TEXT, close REAL, source TEXT
            );
            CREATE TABLE benchmarks_daily (
                benchmark TEXT, date TEXT, close REAL, source TEXT
            );
            """
        )

    def tearDown(self):
        self.conn.close()

    def test_entry_uses_first_market_session_on_or_after_date(self):
        self.conn.execute(
            "INSERT INTO prices_daily VALUES (1, '2026-01-05', 101.0, 'test')"
        )

        point = get_stock_price_on_or_after(
            self.conn, 1, dt.date(2026, 1, 3)
        )

        self.assertEqual(point.date, dt.date(2026, 1, 5))
        self.assertEqual(point.close, 101.0)

    def test_price_outside_allowed_gap_is_rejected(self):
        self.conn.execute(
            "INSERT INTO benchmarks_daily VALUES ('SPY', '2026-01-20', 500.0, 'test')"
        )

        point = get_benchmark_price_on_or_after(
            self.conn, "SPY", dt.date(2026, 1, 3), max_gap_days=7
        )

        self.assertIsNone(point)

    def test_null_close_is_skipped_in_favor_of_next_session(self):
        self.conn.execute(
            "INSERT INTO prices_daily VALUES (1, '2026-01-05', NULL, 'test')"
        )
        self.conn.execute(
            "INSERT INTO prices_daily VALUES (1, '2026-01-06', 102.0, 'test')"
        )

        point = get_stock_price_on_or_after(self.conn, 1, dt.date(2026, 1, 5))

        self.assertEqual(point.date, dt.date(2026, 1, 6))
        self.assertEqual(point.close, 102.0)


class MarketDataConversionTests(unittest.TestCase):
    def test_nan_and_missing_closes_never_reach_the_cache(self):
        index = pd.DatetimeIndex(
            ["2026-01-05", "2026-01-06", "2026-01-07"], tz="America/New_York"
        )
        history = pd.DataFrame({"Close": [100.0, float("nan"), 101.5]}, index=index)

        self.assertEqual(
            history_to_rows(history),
            [("2026-01-05", 100.0), ("2026-01-07", 101.5)],
        )

    def test_share_class_symbols_use_yahoo_dash_form(self):
        self.assertEqual(yfinance_symbol("BRK.B"), "BRK-B")
        self.assertEqual(yfinance_symbol("AAPL"), "AAPL")


if __name__ == "__main__":
    unittest.main()
