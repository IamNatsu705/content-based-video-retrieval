"""Unit and integration tests for the 16-dimensional feature group A."""

import unittest
from pathlib import Path

import numpy as np

from cbvr.features.feature_a import (
    FEATURE_A_NAMES,
    extract_feature_a_from_path,
    summarize_feature_a,
)


class FeatureASummaryTests(unittest.TestCase):
    def test_computes_the_16_statistics_and_uses_only_adjacent_pairs(self) -> None:
        a_vectors = np.array(
            [[1.0, 0.0], [2.0, 0.0], [9.0, 9.0], [4.0, 0.0]],
            dtype=np.float32,
        )
        motion_valid = np.array([True, True, False, True])
        center_displacements = np.array(
            [[0.1, 0.0], [0.1, 0.0], [9.0, 9.0], [0.1, 0.0]],
            dtype=np.float32,
        )
        center_valid = np.array([True, True, False, True])
        bbox_ratios = np.array([0.5, 0.6, 0.0, 0.8], dtype=np.float32)
        bbox_valid = motion_valid.copy()

        result = summarize_feature_a(
            a_vectors=a_vectors,
            motion_valid=motion_valid,
            center_displacements=center_displacements,
            center_valid=center_valid,
            bbox_ratios=bbox_ratios,
            bbox_valid=bbox_valid,
            valid_region_frames=5,
            frame_count=5,
        )

        self.assertEqual(result.vector.shape, (16,))
        self.assertEqual(len(FEATURE_A_NAMES), 16)
        np.testing.assert_allclose(result.vector[0], 7.0 / 3.0, rtol=1e-6)
        np.testing.assert_allclose(result.vector[1], 0.0, atol=1e-7)
        np.testing.assert_allclose(result.vector[4:8], [1.5, 2.0, 3.0, 7 / 3])
        np.testing.assert_allclose(result.vector[8], 7.0 / 4.0)
        np.testing.assert_allclose(result.vector[9:11], [0.075, 0.0])
        np.testing.assert_allclose(result.vector[11], 1.0)
        np.testing.assert_allclose(result.vector[12:14], [1.0, 0.0])
        np.testing.assert_allclose(result.vector[14], (0.5 + 0.6 + 0.8) / 3)
        self.assertEqual(result.quality.valid_adjacent_changes, 1)

    def test_zero_fills_missing_measurements_but_marks_them_invalid(self) -> None:
        result = summarize_feature_a(
            a_vectors=np.zeros((2, 2), dtype=np.float32),
            motion_valid=np.zeros(2, dtype=bool),
            center_displacements=np.zeros((2, 2), dtype=np.float32),
            center_valid=np.zeros(2, dtype=bool),
            bbox_ratios=np.zeros(2, dtype=np.float32),
            bbox_valid=np.zeros(2, dtype=bool),
            valid_region_frames=0,
            frame_count=3,
        )
        np.testing.assert_array_equal(result.vector, np.zeros(16))
        self.assertFalse(result.quality.motion_statistics_valid)
        self.assertFalse(result.quality.center_statistics_valid)
        self.assertFalse(result.quality.change_statistics_valid)
        self.assertFalse(result.quality.bbox_statistics_valid)


class FeatureARealVideoIntegrationTests(unittest.TestCase):
    def test_extracts_a_finite_vector_from_one_kth_clip(self) -> None:
        video_path = Path("data/raw/boxing/person01_boxing_d1.mp4")
        if not video_path.exists():
            self.skipTest("local KTH dataset is not available")

        result, diagnostics, _ = extract_feature_a_from_path(video_path)

        self.assertEqual(result.vector.shape, (16,))
        self.assertTrue(np.all(np.isfinite(result.vector)))
        self.assertGreater(result.quality.valid_motion_pairs, 0)
        self.assertEqual(diagnostics.a_vectors.shape[1], 2)


if __name__ == "__main__":
    unittest.main()
