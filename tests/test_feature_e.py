"""Unit and integration tests for the 48-dimensional feature group E."""

import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from cbvr.features.feature_e import (
    FEATURE_E_NAMES,
    extract_feature_e_from_path,
    measure_normalized_frame,
    normalize_person_frame,
    summarize_feature_e,
)


class FeatureEShapeAndAppearanceTests(unittest.TestCase):
    def test_normalization_keeps_binary_mask_and_expected_size(self) -> None:
        frame = np.arange(12 * 16, dtype=np.uint8).reshape(12, 16)
        mask = np.zeros_like(frame, dtype=bool)
        mask[2:10, 4:12] = True

        image, normalized_mask, valid = normalize_person_frame(
            frame, mask, (4, 2, 8, 8)
        )

        self.assertTrue(valid)
        self.assertEqual(image.shape, (32, 32))
        self.assertEqual(normalized_mask.shape, (32, 32))
        self.assertEqual(normalized_mask.dtype, np.bool_)
        self.assertTrue(np.all(normalized_mask))

    def test_measurement_matches_projection_grid_and_histogram_definition(self) -> None:
        image = np.full((32, 32), 128, dtype=np.uint8)
        mask = np.zeros((32, 32), dtype=bool)
        mask[:, :16] = True

        projections, gray_cells, histogram = measure_normalized_frame(image, mask)

        np.testing.assert_allclose(projections, np.full(8, 0.5))
        expected_cells = np.tile([128 / 255, 0.0], 4)
        np.testing.assert_allclose(gray_cells, expected_cells, atol=1e-7)
        expected_histogram = np.zeros(16)
        expected_histogram[8] = 1.0
        np.testing.assert_array_equal(histogram, expected_histogram)

    def test_gray_cells_use_full_cell_area_as_denominator(self) -> None:
        image = np.full((32, 32), 255, dtype=np.uint8)
        mask = np.zeros((32, 32), dtype=bool)
        mask[:8, :8] = True

        _, gray_cells, _ = measure_normalized_frame(image, mask)

        self.assertAlmostEqual(float(gray_cells[0]), 0.5)
        np.testing.assert_array_equal(gray_cells[1:], np.zeros(7))

    def test_summary_has_stable_order_and_population_statistics(self) -> None:
        projections = np.zeros((3, 8), dtype=np.float32)
        projections[0] = 0.25
        projections[2] = 0.75
        gray_cells = np.zeros((3, 8), dtype=np.float32)
        gray_cells[0] = np.arange(8) / 10
        gray_cells[2] = np.arange(8) / 10 + 0.2
        histograms = np.zeros((3, 16), dtype=np.float32)
        histograms[0, 2] = 1.0
        histograms[2, 4] = 1.0
        valid = np.array([True, False, True])

        result = summarize_feature_e(
            projection_values=projections,
            gray_cell_values=gray_cells,
            histogram_values=histograms,
            frame_valid=valid,
            valid_region_frames=2,
            normalized_mask_area_ratios=np.array([0.5, 0.0, 0.25]),
        )

        self.assertEqual(result.vector.shape, (48,))
        self.assertEqual(len(FEATURE_E_NAMES), 48)
        np.testing.assert_allclose(result.vector[:4], [0.5, 0.25, 0.5, 0.25])
        np.testing.assert_allclose(result.vector[16:20], [0.1, 0.1, 0.2, 0.1])
        self.assertAlmostEqual(float(result.vector[34]), 0.5)
        self.assertAlmostEqual(float(result.vector[36]), 0.5)
        self.assertEqual(result.quality.normalized_frame_count, 2)
        self.assertAlmostEqual(result.quality.mean_normalized_mask_area_ratio, 0.375)

    def test_missing_frames_are_zero_filled_and_flagged(self) -> None:
        result = summarize_feature_e(
            projection_values=np.zeros((2, 8), dtype=np.float32),
            gray_cell_values=np.zeros((2, 8), dtype=np.float32),
            histogram_values=np.zeros((2, 16), dtype=np.float32),
            frame_valid=np.zeros(2, dtype=bool),
            valid_region_frames=1,
            normalized_mask_area_ratios=np.zeros(2, dtype=np.float32),
        )

        np.testing.assert_array_equal(result.vector, np.zeros(48))
        self.assertFalse(any(result.quality.projection_statistics_valid))
        self.assertFalse(any(result.quality.gray_cell_statistics_valid))
        self.assertFalse(result.quality.histogram_statistics_valid)
        self.assertEqual(result.quality.empty_normalized_masks, 1)


class FeatureERealVideoIntegrationTests(unittest.TestCase):
    def test_extracts_a_finite_vector_from_one_kth_clip(self) -> None:
        video_path = Path("data/raw/walking/person01_walking_d1.mp4")
        if not video_path.exists():
            self.skipTest("local KTH dataset is not available")

        result, diagnostics, _ = extract_feature_e_from_path(video_path)

        self.assertEqual(result.vector.shape, (48,))
        self.assertTrue(np.all(np.isfinite(result.vector)))
        self.assertGreater(result.quality.normalized_frame_count, 0)
        self.assertEqual(diagnostics.normalized_images.shape[1:], (32, 32))
        self.assertAlmostEqual(float(np.sum(result.vector[32:])), 1.0, places=5)

    def test_vector_does_not_change_when_the_same_video_is_renamed(self) -> None:
        video_path = Path("data/raw/boxing/person01_boxing_d1.mp4")
        if not video_path.exists():
            self.skipTest("local KTH dataset is not available")

        original, _, _ = extract_feature_e_from_path(video_path)
        with tempfile.TemporaryDirectory() as temporary_directory:
            renamed = Path(temporary_directory) / "unrelated_label_and_person.mp4"
            shutil.copyfile(video_path, renamed)
            copied, _, _ = extract_feature_e_from_path(renamed)

        np.testing.assert_array_equal(original.vector, copied.vector)
        self.assertEqual(original.quality, copied.quality)


if __name__ == "__main__":
    unittest.main()
