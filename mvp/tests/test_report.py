import csv
import tempfile
import unittest
from pathlib import Path

from lib.report import write_csv, write_report


class CsvSafetyTests(unittest.TestCase):
    def test_untrusted_text_cannot_become_a_spreadsheet_formula(self):
        row = {
            "creator": "@creator",
            "video_title": '=HYPERLINK("https://example.test","Click")',
            "snippet": "+cmd",
            "alpha": -0.26,
            "action": "buy",
        }

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "recommendations.csv"
            write_csv(str(path), [row])
            with path.open(newline="", encoding="utf-8") as file:
                written = next(csv.DictReader(file))

        self.assertEqual(written["creator"], "'@creator")
        self.assertEqual(written["video_title"], '\'=HYPERLINK("https://example.test","Click")')
        self.assertEqual(written["snippet"], "'+cmd")
        self.assertEqual(written["alpha"], "-0.26")
        self.assertEqual(written["action"], "buy")


class ReportSafetyTests(unittest.TestCase):
    def test_untrusted_youtube_text_is_html_escaped(self):
        overview = {
            "generated_at": "2026-08-29T00:00:00Z",
            "benchmark": "SPY",
            "videos_processed": 1,
            "videos_skipped": 0,
            "recommendations_total": 1,
            "conflicts_skipped": 0,
            "completed_horizons": 0,
            "pending_horizons": 1,
            "missing_data_horizons": 0,
        }
        creators = [
            {
                "name": "<script>creator()</script>",
                "videos_analyzed": 1,
                "rec_count": 1,
                "metrics": [],
            }
        ]
        rows = [
            {
                "creator": "Creator",
                "video_title": "<img src=x onerror=alert(1)>",
                "video_url": "https://youtube.test/watch?v=x\" onclick=\"alert(1)",
                "evidence_url": "https://youtube.test/watch?v=x&t=5s",
                "published_at": "2026-01-01",
                "action": "buy",
                "ticker": "AAPL",
                "horizon_days": 365,
                "evaluation_status": "pending",
                "status_reason": "Horizon has not elapsed",
                "target_exit_date": "2027-01-01",
                "entry_date": "2026-01-02",
                "entry_price": 100.0,
                "exit_date": None,
                "exit_price": None,
                "stock_return": None,
                "benchmark_return": None,
                "alpha": None,
                "category": "Pending",
                "snippet": "<script>alert(1)</script>",
                "timestamp": "0:00:05",
            }
        ]

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.html"
            write_report(str(path), overview, creators, rows)
            document = path.read_text(encoding="utf-8")

        self.assertNotIn("<script>creator()", document)
        self.assertNotIn("<script>alert(1)", document)
        self.assertIn("&lt;script&gt;creator()&lt;/script&gt;", document)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", document)
        self.assertIn("&quot; onclick=&quot;", document)


if __name__ == "__main__":
    unittest.main()
