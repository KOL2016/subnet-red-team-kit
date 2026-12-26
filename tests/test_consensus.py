from __future__ import annotations

import random
import unittest

from redteam.attacks import power_law_stakes
from redteam.consensus import (
    consensus_deviation,
    gini,
    weighted_median,
    yuma_consensus,
)


class ConsensusTests(unittest.TestCase):
    def test_weighted_median_respects_stake(self) -> None:
        self.assertEqual(weighted_median([0.1, 0.5, 0.9], [0.45, 0.10, 0.45]), 0.5)
        self.assertEqual(weighted_median([1.0, 2.0, 3.0], [0.6, 0.2, 0.2]), 1.0)

    def test_gini_zero_for_equal_values(self) -> None:
        self.assertAlmostEqual(gini([1.0, 1.0, 1.0, 1.0]), 0.0, places=9)

    def test_gini_positive_for_concentrated_values(self) -> None:
        self.assertGreater(gini([0.0, 0.0, 0.0, 10.0]), 0.5)

    def test_gini_rejects_non_finite_and_negative_values(self) -> None:
        for values in (
            [1.0, float("inf")],
            [1.0, float("-inf")],
            [1.0, float("nan")],
            [1.0, -0.5],
        ):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    gini(values)

    def test_consensus_sums_to_one(self) -> None:
        rows = [
            [0.8, 0.2, 0.1],
            [0.7, 0.3, 0.1],
            [0.1, 0.9, 0.2],
        ]
        result = yuma_consensus(rows, [0.5, 0.3, 0.2])
        self.assertEqual(len(result), 3)
        self.assertAlmostEqual(sum(result), 1.0, places=9)

    def test_empty_consensus(self) -> None:
        self.assertEqual(yuma_consensus([], []), [])

    def test_all_zero_scores_return_zeros_not_uniform(self) -> None:
        rows = [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]
        result = yuma_consensus(rows, [0.6, 0.4])
        self.assertEqual(result, [0.0, 0.0, 0.0])

    def test_rows_are_normalized_before_median(self) -> None:
        # Issue #1 example: raw rows [0.9, 0.1] and [0.01, 0.09] are on
        # different scales; normalizing each row gives [0.9, 0.1] and
        # [0.1, 0.9], so equal-stake consensus must be [0.5, 0.5].
        rows = [[0.9, 0.1], [0.01, 0.09]]
        result = yuma_consensus(rows, [0.5, 0.5])
        self.assertAlmostEqual(result[0], 0.5, places=9)
        self.assertAlmostEqual(result[1], 0.5, places=9)

    def test_single_zero_row_is_handled(self) -> None:
        rows = [[0.0, 0.0], [0.8, 0.2]]
        result = yuma_consensus(rows, [0.5, 0.5])
        self.assertEqual(len(result), 2)
        self.assertTrue(all(value >= 0.0 for value in result))
        self.assertAlmostEqual(sum(result), 0.0, places=9)

    def test_mean_mode_uses_stake_weighted_mean_without_median_clipping(self) -> None:
        rows = [[1.0, 0.0], [0.0, 1.0]]
        result = yuma_consensus(rows, [0.8, 0.2], consensus_mode="mean")
        self.assertAlmostEqual(result[0], 0.8, places=9)
        self.assertAlmostEqual(result[1], 0.2, places=9)

    def test_mean_mode_differs_from_weighted_median_when_weight_is_concentrated(self) -> None:
        rows = [[0.9, 0.1], [0.6, 0.4], [0.3, 0.7]]
        stakes = [0.4, 0.3, 0.3]
        median = yuma_consensus(rows, stakes, consensus_mode="weighted_median")
        mean_mode = yuma_consensus(rows, stakes, consensus_mode="mean")
        self.assertAlmostEqual(mean_mode[0], 0.63, places=9)
        self.assertAlmostEqual(median[0], 0.51 / (0.51 + 0.28), places=6)
        self.assertNotAlmostEqual(median[0], mean_mode[0], places=4)

    def test_unknown_consensus_mode_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            yuma_consensus([[1.0, 0.0]], [1.0], consensus_mode="majority")

    def test_non_finite_or_negative_stakes_are_rejected(self) -> None:
        for stake in (float("nan"), float("inf"), -1.0):
            with self.subTest(stake=stake):
                with self.assertRaises(ValueError):
                    yuma_consensus([[1.0, 0.0], [0.0, 1.0]], [stake, 0.5])

    def test_weighted_median_rejects_invalid_weights(self) -> None:
        for weights in (
            [-0.45, 0.45, 0.10],
            [0.0, 0.0, 0.0],
            [float("nan"), 0.5, 0.5],
            [float("inf"), 0.5, 0.5],
        ):
            with self.subTest(weights=weights):
                with self.assertRaises(ValueError):
                    weighted_median([0.1, 0.5, 0.9], weights)

    def test_consensus_deviation_validates_shapes_and_stakes(self) -> None:
        with self.assertRaises(ValueError):
            consensus_deviation([[1.0, 0.0], [0.0, 1.0]], [0.5, 0.5], [1.0])
        with self.assertRaises(ValueError):
            consensus_deviation([[1.0, 0.0, 1.0]], [0.5, 0.5], [1.0])
        with self.assertRaises(ValueError):
            consensus_deviation(
                [[1.0, 0.0], [0.0, 1.0]], [0.5, 0.5], [float("nan"), 1.0]
            )
        with self.assertRaises(ValueError):
            consensus_deviation(
                [[1.0, 0.0], [0.0, 1.0]], [0.5, 0.5], [-1.0, 1.0]
            )

    def test_zero_validator_stakes_fall_back_to_equal_weight_mean(self) -> None:
        result = yuma_consensus([[1.0, 0.0], [0.0, 1.0]], [0.0, 0.0])
        self.assertAlmostEqual(result[0], 0.5, places=9)
        self.assertAlmostEqual(result[1], 0.5, places=9)

    def test_lower_alpha_means_higher_stake_concentration(self) -> None:
        # Docs used to state the direction backwards. Larger exponent alpha
        # makes power_law_stakes less concentrated (lower Gini).
        low_alpha = power_law_stakes(1000, 1.2, random.Random(7))
        high_alpha = power_law_stakes(1000, 3.0, random.Random(7))
        self.assertGreater(gini(low_alpha), gini(high_alpha))


if __name__ == "__main__":
    unittest.main()
