"""Checks for the staged six-feature similarity score."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import evaluate_weighted_similarity as weighted  # noqa: E402


class WeightedSimilarityTests(unittest.TestCase):
    def test_weights_are_positive_and_sum_to_one(self) -> None:
        weights = weighted._normalize_weights(weighted.SEMANTIC_PRIOR)
        self.assertTrue(all(value > 0 for value in weights.values()))
        self.assertAlmostEqual(sum(weights.values()), 1.0)
        self.assertGreater(weights["b"], weights["e"])

    def test_all_six_pairs_are_normalized_then_weighted(self) -> None:
        data = {
            "paths": ["query", "candidate"], "people": np.array([1, 2]),
            "labels": np.array(["walking", "walking"]),
            "groups": {g: {"masks": np.ones((2, 2), dtype=bool)} for g in weighted.GROUPS},
        }
        profile = {g: {"active": np.ones(2, dtype=bool),
                       "usable": np.ones(2, dtype=bool),
                       "z": np.array([[0.0, 0.0], [2.0, 0.0]])} for g in weighted.GROUPS}
        calibration = {
            "scales": {g: np.sqrt(2) for g in weighted.GROUPS},
            "weights": {
                "raw_design": weighted._normalize_weights(weighted.RAW_DESIGN),
                "normalized_equal": weighted._normalize_weights({g: 1.0 for g in weighted.GROUPS}),
                "normalized_semantic": weighted._normalize_weights(weighted.SEMANTIC_PRIOR),
                "normalized_reliability": weighted._normalize_weights(weighted.SEMANTIC_PRIOR),
            },
        }
        result = weighted.score_query(data, profile, calibration, 0, np.array([1]))
        hit = result["normalized_semantic"]["top5"][0]
        self.assertEqual(set(hit["raw_distances"]), set(weighted.GROUPS))
        self.assertTrue(all(np.isclose(value, 1.0) for value in hit["normalized_distances"].values()))
        self.assertTrue(all(np.isclose(value, 0.5) for value in hit["group_similarities"].values()))
        self.assertAlmostEqual(sum(hit["weighted_contributions"].values()), 0.5)
        self.assertAlmostEqual(hit["score"], 0.5)

    def test_missing_one_group_rejects_query(self) -> None:
        data = {"groups": {}}
        profile = {g: {"usable": np.array([g != "d", True])} for g in weighted.GROUPS}
        result = weighted.score_query(data, profile, {}, 0, np.array([1]))
        self.assertTrue(all(item["reason"] == "incomplete_six_group_query" for item in result.values()))


if __name__ == "__main__":
    unittest.main()
