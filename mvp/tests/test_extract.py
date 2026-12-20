import unittest

from lib.extract import extract_recommendations
from lib.tickers import TickerUniverse


def segment(text, start_ms=0):
    return {"text": text, "start_ms": start_ms, "end_ms": start_ms + 1_000}


class RecommendationExtractionTests(unittest.TestCase):
    def setUp(self):
        self.universe = TickerUniverse(
            [
                {"symbol": "AAPL", "name": "Apple Inc", "exchange": "NASDAQ", "market": "US"},
                {"symbol": "AMZN", "name": "Amazon.com Inc", "exchange": "NASDAQ", "market": "US"},
                {"symbol": "GOOGL", "name": "Alphabet Inc", "exchange": "NASDAQ", "market": "US"},
                {"symbol": "NFLX", "name": "Netflix Inc", "exchange": "NASDAQ", "market": "US"},
                {"symbol": "NVDA", "name": "NVIDIA Corp", "exchange": "NASDAQ", "market": "US"},
                {"symbol": "PYPL", "name": "PayPal Holdings Inc", "exchange": "NASDAQ", "market": "US"},
                {"symbol": "UBER", "name": "Uber Technologies Inc", "exchange": "NYSE", "market": "US"},
            ]
        )

    def test_explicit_bullish_statement_is_a_buy(self):
        recommendations, conflicts = extract_recommendations(
            [segment("I am bullish on Uber at this valuation.")], self.universe
        )

        self.assertEqual(conflicts, [])
        self.assertEqual(
            [(item["action"], item["symbol"]) for item in recommendations],
            [("buy", "UBER")],
        )
        self.assertIn("bullish on Uber", recommendations[0]["snippet"])

    def test_negated_sell_and_hold_are_not_recommendations(self):
        recommendations, conflicts = extract_recommendations(
            [
                segment("I refuse to sell Google."),
                segment("I bought PayPal, but I won't hold it for a decade.", 1_000),
            ],
            self.universe,
        )

        self.assertEqual(conflicts, [])
        self.assertEqual(
            [(item["action"], item["symbol"]) for item in recommendations],
            [("buy", "PYPL")],
        )

    def test_hypothetical_and_third_party_calls_are_not_attributed_to_creator(self):
        recommendations, conflicts = extract_recommendations(
            [
                segment(
                    "I am tempted to buy Netflix before I buy. Next up, Nvidia was suggested by several analysts."
                )
            ],
            self.universe,
        )

        self.assertEqual(conflicts, [])
        self.assertEqual(recommendations, [])

    def test_first_person_recommendation_is_attributed_to_creator(self):
        recommendations, conflicts = extract_recommendations(
            [segment("I recommend Nvidia for the long term.")], self.universe
        )

        self.assertEqual(conflicts, [])
        self.assertEqual(
            [(item["action"], item["symbol"]) for item in recommendations],
            [("buy", "NVDA")],
        )

    def test_generic_recommended_list_is_not_a_personal_call(self):
        recommendations, conflicts = extract_recommendations(
            [
                segment(
                    "I agree on Amazon but this concludes the list of the 14 most recommended stocks for 2026."
                )
            ],
            self.universe,
        )

        self.assertEqual(conflicts, [])
        self.assertEqual(recommendations, [])

    def test_embedded_speaker_claim_is_not_attributed_to_host(self):
        recommendations, conflicts = extract_recommendations(
            [segment(">> I recently bought more Netflix.")], self.universe
        )

        self.assertEqual(conflicts, [])
        self.assertEqual(recommendations, [])

    def test_conflicting_actions_for_one_ticker_are_skipped(self):
        recommendations, conflicts = extract_recommendations(
            [segment("I bought Apple. I later sold Apple.")], self.universe
        )

        self.assertEqual(recommendations, [])
        self.assertEqual(conflicts[0]["symbol"], "AAPL")
        self.assertEqual(conflicts[0]["actions"], ["buy", "sell"])


if __name__ == "__main__":
    unittest.main()
