import datetime as dt
import sqlite3
import unittest

from lib import db
from run_mvp import (
    evaluate_and_store_returns,
    evaluate_recommendation,
    tickers_with_recommendations,
)


def _seed_recommendation(conn, recommendation_id, youtube_id, ticker_id, symbol):
    conn.execute(
        "INSERT OR IGNORE INTO tickers (id, symbol, name, exchange, market) VALUES (?, ?, ?, '', 'US')",
        (ticker_id, symbol, symbol),
    )
    conn.execute(
        "INSERT OR IGNORE INTO creators (id, name, platform, channel_url) VALUES (1, 'Creator', 'youtube', 'c')"
    )
    conn.execute(
        "INSERT INTO videos (id, creator_id, youtube_id, title, published_at, caption_status) "
        "VALUES (?, 1, ?, 'Video', '2026-01-03', 'available')",
        (recommendation_id, youtube_id),
    )
    conn.execute(
        "INSERT INTO recommendations (id, video_id, creator_id, action, snippet, start_ms, end_ms, confidence) "
        "VALUES (?, ?, 1, 'buy', 'I bought it.', 0, 1000, 0.9)",
        (recommendation_id, recommendation_id),
    )
    conn.execute(
        "INSERT INTO entities (recommendation_id, raw_mention, resolved_ticker_id, resolution_confidence) "
        "VALUES (?, ?, ?, 0.95)",
        (recommendation_id, symbol, ticker_id),
    )


class ReturnsPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        db.init_schema(self.conn)
        _seed_recommendation(self.conn, 1, "video-a", 1, "AAPL")
        self.conn.executescript(
            """
            INSERT INTO prices_daily (ticker_id, date, close, source) VALUES (1, '2026-01-05', 100.0, 'test');
            INSERT INTO prices_daily (ticker_id, date, close, source) VALUES (1, '2026-02-02', 110.0, 'test');
            INSERT INTO benchmarks_daily (benchmark, date, close, source) VALUES ('SPY', '2026-01-05', 500.0, 'test');
            INSERT INTO benchmarks_daily (benchmark, date, close, source) VALUES ('SPY', '2026-02-02', 525.0, 'test');
            """
        )

    def tearDown(self):
        self.conn.close()

    def test_repeated_runs_do_not_duplicate_returns(self):
        for _ in range(3):
            rows = evaluate_and_store_returns(
                self.conn, "SPY", [30], today=dt.date(2026, 2, 3)
            )

        stored = self.conn.execute("SELECT alpha FROM returns").fetchall()
        self.assertEqual(len(stored), 1)
        self.assertAlmostEqual(stored[0]["alpha"], 0.05)
        self.assertEqual([row["evaluation_status"] for row in rows], ["completed"])

    def test_price_refresh_covers_recommendations_from_earlier_runs(self):
        _seed_recommendation(self.conn, 2, "video-b", 2, "PYPL")
        _seed_recommendation(self.conn, 3, "video-c", 1, "AAPL")

        self.assertEqual(
            tickers_with_recommendations(self.conn), [(1, "AAPL"), (2, "PYPL")]
        )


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
