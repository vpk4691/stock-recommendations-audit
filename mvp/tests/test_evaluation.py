import datetime as dt
import sqlite3
import unittest

from run_mvp import evaluate_recommendation


class EvaluationTests(unittest.TestCase):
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
            INSERT INTO prices_daily VALUES (1, '2026-01-05', 100.0, 'test');
            INSERT INTO prices_daily VALUES (1, '2026-02-02', 110.0, 'test');
            INSERT INTO benchmarks_daily VALUES ('SPY', '2026-01-05', 500.0, 'test');
            INSERT INTO benchmarks_daily VALUES ('SPY', '2026-02-02', 525.0, 'test');
            """
        )
        self.recommendation = {
            "youtube_id": "video-id",
            "start_ms": 12_000,
            "creator_name": "Creator",
            "title": "Video",
            "published_at": "2026-01-03",
            "action": "sell",
            "symbol": "AAPL",
            "confidence": 0.9,
            "ticker_id": 1,
            "snippet": "I sold Apple.",
        }

    def tearDown(self):
        self.conn.close()

    def test_completed_sell_uses_real_trading_dates_and_directional_alpha(self):
        result = evaluate_recommendation(
            self.conn,
            self.recommendation,
            "SPY",
            30,
            today=dt.date(2026, 2, 3),
        )

        self.assertEqual(result["evaluation_status"], "completed")
        self.assertEqual(result["entry_date"], "2026-01-05")
        self.assertEqual(result["exit_date"], "2026-02-02")
        self.assertAlmostEqual(result["stock_return"], 0.10)
        self.assertAlmostEqual(result["benchmark_return"], 0.05)
        self.assertAlmostEqual(result["alpha"], -0.05)

    def test_future_horizon_is_pending_and_unscored(self):
        result = evaluate_recommendation(
            self.conn,
            self.recommendation,
            "SPY",
            365,
            today=dt.date(2026, 8, 29),
        )

        self.assertEqual(result["evaluation_status"], "pending")
        self.assertIsNone(result["alpha"])
        self.assertIsNone(result["exit_date"])


if __name__ == "__main__":
    unittest.main()
