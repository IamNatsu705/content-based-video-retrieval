"""Unit and integration tests for the 84-dimensional feature group D."""

import shutil
import tempfile
from types import SimpleNamespace
import unittest
from pathlib import Path

import numpy as np

from cbvr.features.feature_d import (
    FEATURE_D_NAMES,
    FIXED_LAGS,
    GRID_ROWS,
    extract_feature_d_from_path,
    lagged_correlation,
    linear_detrend,
    longest_contiguous_valid_segment,
    row_activity_from_feature_b,
    summarize_feature_d,
)


class FeatureDTemporalTests(unittest.TestCase):
    def test_longest_segment_is_contiguous_and_uses_earliest_tie(self) -> None:
        valid = np.array([False, True, True, False, True, True, False])
        self.assertEqual(longest_contiguous_valid_segment(valid), (1, 3))
        self.assertEqual(
            longest_contiguous_valid_segment(np.zeros(4, dtype=bool)),
            (0, 0),
        )

    def test_linear_detrend_removes_a_linear_signal(self) -> None:
        positions = np.arange(20, dtype=np.float64)
        detrended = linear_detrend(3.5 * positions + 7.0)
        np.testing.assert_allclose(detrended, np.zeros(20), atol=1e-12)

    def test_lagged_correlation_enforces_length_and_detects_periodicity(self) -> None:
        short = np.sin(2 * np.pi * np.arange(24) / 6)
        _, valid_short, overlap_short = lagged_correlation(short, 3)
        self.assertFalse(valid_short)
        self.assertEqual(overlap_short, 21)

        periodic = np.sin(2 * np.pi * np.arange(96) / 12)
        correlation, valid, overlap = lagged_correlation(periodic, 12)
        self.assertTrue(valid)
        self.assertEqual(overlap, 84)
        self.assertGreater(correlation, 0.99)

    def test_row_activity_is_the_mean_of_two_valid_b_cells(self) -> None:
        magnitudes = np.arange(24, dtype=np.float32).reshape(2, 12)
        cell_valid = np.ones((2, 12), dtype=bool)
        cell_valid[1, 3] = False
        diagnostics = SimpleNamespace(
            cell_magnitudes=magnitudes,
            cell_valid=cell_valid,
            pair_valid=np.array([True, True]),
        )

        activity, valid = row_activity_from_feature_b(diagnostics)

        np.testing.assert_allclose(activity[0], [0.5, 2.5, 4.5, 6.5, 8.5, 10.5])
        self.assertFalse(valid[1, 1])
        self.assertEqual(activity[1, 1], 0.0)

    def test_summary_finds_peak_and_builds_all_84_dimensions(self) -> None:
        pair_count = 96
        positions = np.arange(pair_count, dtype=np.float64)
        signal = (
            2.0
            + 0.01 * positions
            + np.sin(2 * np.pi * positions / 12)
            + 0.25 * np.sin(2 * np.pi * positions / 7)
        )
        activity = np.tile(signal[:, None], (1, GRID_ROWS)).astype(np.float32)
        valid = np.ones_like(activity, dtype=bool)

        result, _ = summarize_feature_d(
            row_activity=activity,
            row_valid=valid,
            pair_valid=np.ones(pair_count, dtype=bool),
            valid_region_frames=97,
            frame_count=97,
        )

        self.assertEqual(result.vector.shape, (84,))
        self.assertEqual(len(FEATURE_D_NAMES), 84)
        self.assertTrue(all(result.quality.fixed_lag_valid[0]))
        self.assertEqual(result.quality.fixed_lag_overlap_counts[0][3], 84)
        self.assertTrue(result.quality.peak_valid[0])
        self.assertEqual(result.quality.peak_lag_frames[0], 36)
        np.testing.assert_allclose(result.vector[48], 36 / 48)
        self.assertGreater(result.vector[49], 0.9)

    def test_four_segments_keep_original_time_positions(self) -> None:
        pair_count = 8
        activity = np.zeros((pair_count, GRID_ROWS), dtype=np.float32)
        activity[:, 0] = np.arange(1, pair_count + 1)
        valid = np.zeros_like(activity, dtype=bool)
        valid[[0, 2, 4, 6], 0] = True
        pair_valid = np.any(valid, axis=1)

        result, _ = summarize_feature_d(
            row_activity=activity,
            row_valid=valid,
            pair_valid=pair_valid,
            valid_region_frames=4,
            frame_count=9,
        )

        np.testing.assert_allclose(result.vector[[60, 66, 72, 78]], [1, 3, 5, 7])
        self.assertEqual(
            tuple(row[0] for row in result.quality.segment_observation_counts),
            (1, 1, 1, 1),
        )
        self.assertFalse(any(result.quality.fixed_lag_valid[0]))
        self.assertFalse(result.quality.peak_valid[0])

    def test_missing_signal_is_zero_filled_and_flagged(self) -> None:
        shape = (2, GRID_ROWS)
        result, diagnostics = summarize_feature_d(
            row_activity=np.zeros(shape, dtype=np.float32),
            row_valid=np.zeros(shape, dtype=bool),
            pair_valid=np.zeros(2, dtype=bool),
            valid_region_frames=0,
            frame_count=3,
        )

        np.testing.assert_array_equal(result.vector, np.zeros(84))
        self.assertFalse(any(any(row) for row in result.quality.fixed_lag_valid))
        self.assertFalse(any(result.quality.peak_valid))
        self.assertTrue(np.all(np.isnan(diagnostics["detrended_activity"])))


class FeatureDRealVideoIntegrationTests(unittest.TestCase):
    def test_extracts_a_finite_vector_from_one_kth_clip(self) -> None:
        video_path = Path("data/raw/walking/person01_walking_d1.mp4")
        if not video_path.exists():
            self.skipTest("local KTH dataset is not available")

        result, diagnostics, _ = extract_feature_d_from_path(video_path)

        self.assertEqual(result.vector.shape, (84,))
        self.assertTrue(np.all(np.isfinite(result.vector)))
        self.assertGreater(result.quality.valid_motion_pairs, 0)
        self.assertEqual(diagnostics.fixed_lag_correlations.shape, (6, len(FIXED_LAGS)))

    def test_vector_does_not_change_when_the_same_video_is_renamed(self) -> None:
        video_path = Path("data/raw/boxing/person01_boxing_d1.mp4")
        if not video_path.exists():
            self.skipTest("local KTH dataset is not available")

        original, _, _ = extract_feature_d_from_path(video_path)
        with tempfile.TemporaryDirectory() as temporary_directory:
            renamed = Path(temporary_directory) / "unrelated_label_and_person.mp4"
            shutil.copyfile(video_path, renamed)
            copied, _, _ = extract_feature_d_from_path(renamed)

        np.testing.assert_array_equal(original.vector, copied.vector)
        self.assertEqual(original.quality, copied.quality)


if __name__ == "__main__":
    unittest.main()
