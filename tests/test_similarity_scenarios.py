"""Checks for validity handling and the metrics used by the retrieval experiment."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

import numpy as np


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "evaluate_similarity_scenarios.py"
SPEC = importlib.util.spec_from_file_location("similarity_scenarios", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
experiment = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(experiment)


class SimilarityScenarioTests(unittest.TestCase):
    def test_b_unobserved_cell_masks_its_histogram_and_magnitude(self) -> None:
        quality = {"histogram_valid": True, "cell_statistics_valid": [False] + [True] * 11}
        mask = experiment._mask("b", quality)
        self.assertFalse(mask[:8].any())
        self.assertTrue(mask[8:96].all())
        self.assertFalse(mask[96:98].any())
        self.assertTrue(mask[98:].all())

    def test_d_missing_lag_is_masked_but_valid_zero_is_retained(self) -> None:
        quality = {
            "fixed_lag_valid": [[False] + [True] * 7] + [[True] * 8 for _ in range(5)],
            "peak_valid": [False, True, True, True, True, True],
            "segment_statistics_valid": [[True] * 6 for _ in range(4)],
        }
        mask = experiment._mask("d", quality)
        self.assertEqual(mask.shape, (84,))
        self.assertFalse(mask[0])
        self.assertTrue(mask[1])
        self.assertFalse(mask[48])
        self.assertFalse(mask[49])
        self.assertTrue(mask[50] and mask[60] and mask[-1])

    def test_euclidean_retains_magnitude_while_cosine_drops_it(self) -> None:
        data = {"groups": {"a": {"masks": np.ones((2, 2), dtype=bool)}}}
        profile = {"a": {"active": np.ones(2, dtype=bool),
                         "usable": np.ones(2, dtype=bool),
                         "z": np.array([[1.0, 2.0], [3.0, 6.0]])}}
        gallery = np.array([1])
        euclidean, fraction = experiment._group_distances(data, profile, "a", 0, gallery, cosine=False)
        cosine, _ = experiment._group_distances(data, profile, "a", 0, gallery, cosine=True)
        self.assertTrue(np.isclose(euclidean[0], np.sqrt(10)))
        self.assertTrue(np.isclose(cosine[0], 0))
        self.assertEqual(fraction[0], 1)

    def test_missing_dimension_cannot_create_zero_distance(self) -> None:
        data = {"groups": {"a": {"masks": np.array([[True, False], [False, True]])}}}
        profile = {"a": {"active": np.ones(2, dtype=bool),
                         "usable": np.ones(2, dtype=bool),
                         "z": np.array([[0.0, 0.0], [0.0, 0.0]])}}
        distance, _ = experiment._group_distances(data, profile, "a", 0, np.array([1]), cosine=False)
        self.assertTrue(np.isnan(distance[0]))

    def test_profile_uses_training_rows_only(self) -> None:
        groups = {}
        for group, size in experiment.SIZES.items():
            values = np.zeros((3, size))
            values[:, 0] = [1.0, 3.0, 100.0]
            groups[group] = {"values": values, "masks": np.ones((3, size), dtype=bool),
                             "counts": np.array([30, 30, 30]), "ratios": np.ones(3)}
        profile = experiment.fit_profile({"groups": groups}, np.array([0, 1]))
        for group in experiment.GROUPS:
            self.assertEqual(profile[group]["mean"][0], 2.0)
            self.assertEqual(profile[group]["scale"][0], 1.0)

    def test_six_group_scenario_rejects_query_missing_d(self) -> None:
        profile = {group: {"usable": np.array([group != "d", True])}
                   for group in experiment.GROUPS}
        result = experiment.rank_query({}, profile, {}, "fusion_euclidean", 0, np.array([1]))
        self.assertEqual(result["reason"], "incomplete_six_group_query")
        self.assertEqual(result["top5"], [])


if __name__ == "__main__":
    unittest.main()
