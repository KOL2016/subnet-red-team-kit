from __future__ import annotations

import unittest

from redteam.consensus import gini, weighted_median, yuma_consensus


class ConsensusTests(unittest.TestCase):
    def test_weighted_median_respects_stake(self) -> None:
        self.assertEqual(weighted_median([0.1, 0.5, 0.9], [0.45, 0.10, 0.45]), 0.5)
        self.assertEqual(weighted_median([1.0, 2.0, 3.0], [0.6, 0.2, 0.2]), 1.0)

    def test_gini_zero_for_equal_values(self) -> None:
        self.assertAlmostEqual(gini([1.0, 1.0, 1.0, 1.0]), 0.0, places=9)

    def test_gini_positive_for_concentrated_values(self) -> None:
        self.assertGreater(gini([0.0, 0.0, 0.0, 10.0]), 0.5)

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


if __name__ == "__main__":
    unittest.main()
