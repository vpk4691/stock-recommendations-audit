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


def calls(text, universe):
    recommendations, _ = extract_recommendations([segment(text)], universe)
    return [(item["action"], item["symbol"]) for item in recommendations]


class EntityResolutionTests(unittest.TestCase):
    """Names and symbols as they appear in data/tickers_us.csv."""

    def setUp(self):
        names = {
            "A": "Agilent Technologies",
            "JNJ": "Johnson & Johnson",
            "KO": "Coca-Cola Company (The)",
            "LOW": "Lowe's",
            "MCD": "McDonald's",
            "NVDA": "Nvidia",
            "O": "Realty Income",
            "ORLY": "O’Reilly Automotive",
            "PG": "Procter & Gamble",
            "T": "AT&T",
            "TMUS": "T-Mobile US",
        }
        self.universe = TickerUniverse(
            [
                {"symbol": symbol, "name": name, "exchange": "", "market": "US"}
                for symbol, name in names.items()
            ]
        )

    def test_company_names_containing_punctuation_resolve(self):
        cases = {
            "McDonald's": "MCD",
            "McDonald’s": "MCD",
            "Coca-Cola": "KO",
            "Procter & Gamble": "PG",
            "Johnson & Johnson": "JNJ",
            "AT&T": "T",
            "Lowe's": "LOW",
        }
        for spoken, symbol in cases.items():
            with self.subTest(spoken=spoken):
                self.assertEqual(
                    calls(f"I am buying {spoken} right now.", self.universe),
                    [("buy", symbol)],
                )

    def test_symbol_fragments_inside_other_names_are_not_tickers(self):
        self.assertEqual(calls("I am buying T-Mobile right now.", self.universe), [])
        self.assertEqual(calls("I am buying O'Reilly right now.", self.universe), [])

    def test_one_letter_words_are_not_ticker_mentions(self):
        self.assertEqual(
            calls("I bought a house. A lot of people asked me about it.", self.universe),
            [],
        )

    def test_name_initials_require_punctuation_in_the_text(self):
        self.assertEqual(calls("I bought my phone at T-Mobile.", self.universe), [])

    def test_bare_symbols_and_possessives_still_resolve(self):
        self.assertEqual(calls("I am buying NVDA today.", self.universe), [("buy", "NVDA")])
        self.assertEqual(
            calls("I bought NVDA's dip yesterday.", self.universe), [("buy", "NVDA")]
        )


class PrecisionGuardTests(unittest.TestCase):
    """Everyday speech that previously produced false calls, plus true-call controls."""

    def setUp(self):
        names = {
            "AAPL": "Apple Inc.",
            "BBY": "Best Buy",
            "MSFT": "Microsoft",
            "NVDA": "Nvidia",
            "PLTR": "Palantir Technologies",
            "TGT": "Target Corporation",
            "TSLA": "Tesla, Inc.",
        }
        self.universe = TickerUniverse(
            [
                {"symbol": symbol, "name": name, "exchange": "", "market": "US"}
                for symbol, name in names.items()
            ]
        )

    def test_everyday_phrases_are_not_calls(self):
        phrases = [
            "Hold on, let me pull up the Apple chart.",
            "Okay. Keep an eye on Nvidia next week.",
            "Keep in mind Apple reports next week.",
            "I keep hearing about Palantir everywhere.",
            "I think Nvidia held up well.",
            "I put my Tesla order on hold.",
            "I think Best Buy is overvalued here.",
            "I think the sell-off in Nvidia is overdone.",
            "Sell-side analysts love Microsoft.",
            "I'm a buy-and-hold investor in Apple.",
            "My price target is high. I would buy more index funds.",
            "I'm buying the dip in bonds. Tesla is way overvalued.",
        ]
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertEqual(calls(phrase, self.universe), [])

    def test_true_calls_survive_the_guards(self):
        cases = {
            "I'm holding on to my Apple shares.": [("hold", "AAPL")],
            "I would keep Nvidia for the long run.": [("hold", "NVDA")],
            "Hold Palantir.": [("hold", "PLTR")],
            "I'd buy Target at this price.": [("buy", "TGT")],
            "I sold Microsoft last week.": [("sell", "MSFT")],
            "The stock fell to $4.50, so I bought Tesla.": [("buy", "TSLA")],
        }
        for phrase, expected in cases.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(calls(phrase, self.universe), expected)


if __name__ == "__main__":
    unittest.main()
