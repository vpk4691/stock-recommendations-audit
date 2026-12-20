import datetime as dt
import sqlite3
import unittest

from lib.prices import get_benchmark_price_on_or_after, get_stock_price_on_or_after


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


if __name__ == "__main__":
    unittest.main()
