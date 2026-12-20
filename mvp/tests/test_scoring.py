import datetime as dt
import unittest

from lib.scoring import (
    compute_recommendation_alpha,
    horizon_is_mature,
)


class ScoringTests(unittest.TestCase):
    def test_buy_and_hold_reward_outperformance(self):
        self.assertAlmostEqual(compute_recommendation_alpha("buy", 0.20, 0.05), 0.15)
        self.assertAlmostEqual(compute_recommendation_alpha("hold", 0.20, 0.05), 0.15)

    def test_sell_rewards_underperformance(self):
        self.assertAlmostEqual(compute_recommendation_alpha("sell", -0.10, 0.05), 0.15)
        self.assertAlmostEqual(compute_recommendation_alpha("sell", 0.20, 0.05), -0.15)

    def test_future_horizon_is_not_mature(self):
        self.assertFalse(
            horizon_is_mature(
                dt.date(2026, 1, 17), 365, today=dt.date(2026, 8, 29)
            )
        )


if __name__ == "__main__":
    unittest.main()
