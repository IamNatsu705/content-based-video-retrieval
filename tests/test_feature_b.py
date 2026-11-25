"""Unit and integration tests for the 120-dimensional feature group B."""

import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from cbvr.features.feature_b import (
    CELL_COUNT,
    DIRECTION_BINS,
    FEATURE_B_NAMES,
    extract_feature_b_from_path,
    soft_direction_histogram,
    summarize_feature_b,
)


class FeatureBHistogramTests(unittest.TestCase):
    def test_soft_assignment_splits_between_adjacent_direction_centers(self) -> None:
        angle_22_5 = np.deg2rad(22.5)
        angle_337_5 = np.deg2rad(337.5)
        vectors = np.array(
            [
                [1.0, 0.0],
                [np.cos(np.pi / 4), np.sin(np.pi / 4)],
                [2 * np.cos(angle_22_5), 2 * np.sin(angle_22_5)],
                [2 * np.cos(angle_337_5), 2 * np.sin(angle_337_5)],
            ],
            dtype=np.float64,
        )

        histogram = soft_direction_histogram(vectors)

        np.testing.assert_allclose(histogram[[0, 1, 7]], [3.0, 2.0, 1.0])
        np.testing.assert_allclose(np.sum(histogram), 6.0)
        np.testing.assert_array_equal(histogram[2:7], np.zeros(5))

    def test_global_histogram_normalization_and_cell_statistics(self) -> None:
        histogram_sums = np.zeros((CELL_COUNT, DIRECTION_BINS), dtype=np.float64)
        histogram_sums[0, 0] = 1.0
        histogram_sums[1, 1] = 3.0
        cell_magnitudes = np.zeros((2, CELL_COUNT), dtype=np.float32)
        cell_valid = np.zeros((2, CELL_COUNT), dtype=bool)
        cell_magnitudes[:, 0] = [1.0, 3.0]
        cell_valid[:, 0] = True
        cell_magnitudes[0, 1] = 4.0
        cell_valid[0, 1] = True

        result = summarize_feature_b(
            histogram_sums=histogram_sums,
            cell_magnitudes=cell_magnitudes,
            cell_valid=cell_valid,
            pair_valid=np.array([True, True]),
            valid_region_frames=3,
            frame_count=3,
        )

        self.assertEqual(result.vector.shape, (120,))
        self.assertEqual(len(FEATURE_B_NAMES), 120)
        np.testing.assert_allclose(np.sum(result.vector[:96]), 1.0)
        np.testing.assert_allclose(result.vector[0], 0.25)
        np.testing.assert_allclose(result.vector[9], 0.75)
        np.testing.assert_allclose(result.vector[96:100], [2.0, 1.0, 4.0, 0.0])
        self.assertEqual(result.quality.cell_observation_counts[0:2], (2, 1))
        self.assertFalse(result.quality.cell_statistics_valid[2])

    def test_zero_fills_missing_measurements_and_marks_them_invalid(self) -> None:
        result = summarize_feature_b(
            histogram_sums=np.zeros((CELL_COUNT, DIRECTION_BINS)),
            cell_magnitudes=np.zeros((2, CELL_COUNT), dtype=np.float32),
            cell_valid=np.zeros((2, CELL_COUNT), dtype=bool),
            pair_valid=np.zeros(2, dtype=bool),
            valid_region_frames=0,
            frame_count=3,
        )

        np.testing.assert_array_equal(result.vector, np.zeros(120))
        self.assertFalse(result.quality.histogram_valid)
        self.assertFalse(any(result.quality.cell_statistics_valid))


class FeatureBRealVideoIntegrationTests(unittest.TestCase):
    def test_extracts_a_finite_vector_from_one_kth_clip(self) -> None:
        video_path = Path("data/raw/handwaving/person01_handwaving_d1.mp4")
        if not video_path.exists():
            self.skipTest("local KTH dataset is not available")

        result, diagnostics, _ = extract_feature_b_from_path(video_path)

        self.assertEqual(result.vector.shape, (120,))
        self.assertTrue(np.all(np.isfinite(result.vector)))
        self.assertGreater(result.quality.valid_motion_pairs, 0)
        np.testing.assert_allclose(np.sum(result.vector[:96]), 1.0, rtol=1e-5)
        self.assertEqual(diagnostics.cell_mean_vectors.shape[2], 2)

    def test_vector_does_not_change_when_the_same_video_is_renamed(self) -> None:
        video_path = Path("data/raw/boxing/person01_boxing_d1.mp4")
        if not video_path.exists():
            self.skipTest("local KTH dataset is not available")

        original, _, _ = extract_feature_b_from_path(video_path)
        with tempfile.TemporaryDirectory() as temporary_directory:
            renamed = Path(temporary_directory) / "unrelated_label_and_person.mp4"
            shutil.copyfile(video_path, renamed)
            copied, _, _ = extract_feature_b_from_path(renamed)

        np.testing.assert_array_equal(original.vector, copied.vector)
        self.assertEqual(original.quality, copied.quality)


if __name__ == "__main__":
    unittest.main()
