"""Unit and integration tests for the 24-dimensional feature group C."""

import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from cbvr.features.feature_c import (
    FEATURE_C_NAMES,
    GRID_ROWS,
    bilateral_row_measurements,
    extract_feature_c_from_path,
    summarize_feature_c,
    support_mask_within_box,
)


class FeatureCBilateralTests(unittest.TestCase):
    def test_support_mask_dilates_three_pixels_but_stays_in_box(self) -> None:
        mask = np.zeros((11, 11), dtype=bool)
        mask[5, 5] = True
        support = support_mask_within_box(mask, np.array([3, 3, 5, 5]))

        self.assertEqual(int(np.count_nonzero(support)), 25)
        self.assertTrue(np.all(support[3:8, 3:8]))
        self.assertFalse(np.any(support[:3]))
        self.assertFalse(np.any(support[:, :3]))

    def test_bilateral_measurements_detect_inward_and_outward_motion(self) -> None:
        support = np.ones((GRID_ROWS, 4), dtype=bool)
        inward_flow = np.zeros((GRID_ROWS, 4, 2), dtype=np.float32)
        inward_flow[:, :2, 0] = 1.0
        inward_flow[:, 2:, 0] = -1.0

        left, right, inward, outward, valid, ratio, means = (
            bilateral_row_measurements(
                inward_flow,
                support,
                np.array([0, 0, 4, GRID_ROWS]),
            )
        )

        np.testing.assert_allclose(left, np.ones(GRID_ROWS))
        np.testing.assert_allclose(right, np.ones(GRID_ROWS))
        np.testing.assert_allclose(inward, np.ones(GRID_ROWS))
        np.testing.assert_allclose(outward, np.zeros(GRID_ROWS))
        np.testing.assert_array_equal(valid, np.ones(GRID_ROWS, dtype=bool))
        np.testing.assert_allclose(ratio, np.ones(GRID_ROWS))
        np.testing.assert_allclose(means[:, 0, 0], np.ones(GRID_ROWS))
        np.testing.assert_allclose(means[:, 1, 0], -np.ones(GRID_ROWS))

        outward_flow = -inward_flow
        _, _, inward_2, outward_2, _, _, _ = bilateral_row_measurements(
            outward_flow,
            support,
            np.array([0, 0, 4, GRID_ROWS]),
        )
        np.testing.assert_allclose(inward_2, np.zeros(GRID_ROWS))
        np.testing.assert_allclose(outward_2, np.ones(GRID_ROWS))

    def test_summary_computes_balance_correlation_and_direction_means(self) -> None:
        pair_count = 3
        left = np.zeros((pair_count, GRID_ROWS), dtype=np.float32)
        right = np.zeros_like(left)
        inward = np.zeros_like(left)
        outward = np.zeros_like(left)
        row_valid = np.zeros_like(left, dtype=bool)
        support_ratio = np.zeros_like(left)
        left[:, 0] = [1.0, 2.0, 3.0]
        right[:, 0] = [1.0, 4.0, 3.0]
        inward[:, 0] = [0.2, 0.4, 0.6]
        outward[:, 0] = [0.1, 0.0, 0.2]
        support_ratio[:, 0] = [0.5, 0.75, 1.0]
        row_valid[:, 0] = True
        left[:, 1] = 2.0
        right[:, 1] = 2.0
        row_valid[:, 1] = True

        result = summarize_feature_c(
            left_activity=left,
            right_activity=right,
            inward_motion=inward,
            outward_motion=outward,
            row_valid=row_valid,
            pair_valid=np.ones(pair_count, dtype=bool),
            support_area_ratio=support_ratio,
            valid_region_frames=4,
            frame_count=4,
        )

        expected_correlation = float(np.corrcoef(left[:, 0], right[:, 0])[0, 1])
        self.assertEqual(result.vector.shape, (24,))
        self.assertEqual(len(FEATURE_C_NAMES), 24)
        np.testing.assert_allclose(result.vector[:4], [5 / 6, expected_correlation, 0.4, 0.1])
        np.testing.assert_allclose(result.vector[4], 1.0)
        self.assertTrue(result.quality.correlation_valid[0])
        self.assertFalse(result.quality.correlation_valid[1])
        self.assertFalse(result.quality.row_statistics_valid[2])
        np.testing.assert_allclose(result.quality.support_area_ratio_mean[0], 0.75)

    def test_zero_fills_missing_rows_but_marks_them_invalid(self) -> None:
        shape = (2, GRID_ROWS)
        result = summarize_feature_c(
            left_activity=np.zeros(shape, dtype=np.float32),
            right_activity=np.zeros(shape, dtype=np.float32),
            inward_motion=np.zeros(shape, dtype=np.float32),
            outward_motion=np.zeros(shape, dtype=np.float32),
            row_valid=np.zeros(shape, dtype=bool),
            pair_valid=np.zeros(2, dtype=bool),
            support_area_ratio=np.zeros(shape, dtype=np.float32),
            valid_region_frames=0,
            frame_count=3,
        )

        np.testing.assert_array_equal(result.vector, np.zeros(24))
        self.assertFalse(any(result.quality.row_statistics_valid))
        self.assertFalse(any(result.quality.correlation_valid))


class FeatureCRealVideoIntegrationTests(unittest.TestCase):
    def test_extracts_a_finite_vector_from_one_kth_clip(self) -> None:
        video_path = Path("data/raw/handclapping/person01_handclapping_d1.mp4")
        if not video_path.exists():
            self.skipTest("local KTH dataset is not available")

        result, diagnostics, _ = extract_feature_c_from_path(video_path)

        self.assertEqual(result.vector.shape, (24,))
        self.assertTrue(np.all(np.isfinite(result.vector)))
        self.assertGreater(result.quality.valid_motion_pairs, 0)
        self.assertEqual(diagnostics.half_mean_vectors.shape[1:], (6, 2, 2))

    def test_vector_does_not_change_when_the_same_video_is_renamed(self) -> None:
        video_path = Path("data/raw/boxing/person01_boxing_d1.mp4")
        if not video_path.exists():
            self.skipTest("local KTH dataset is not available")

        original, _, _ = extract_feature_c_from_path(video_path)
        with tempfile.TemporaryDirectory() as temporary_directory:
            renamed = Path(temporary_directory) / "unrelated_label_and_person.mp4"
            shutil.copyfile(video_path, renamed)
            copied, _, _ = extract_feature_c_from_path(renamed)

        np.testing.assert_array_equal(original.vector, copied.vector)
        self.assertEqual(original.quality, copied.quality)


if __name__ == "__main__":
    unittest.main()
