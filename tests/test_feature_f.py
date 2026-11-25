"""Unit and integration tests for the 32-dimensional feature group F."""

import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from cbvr.features.feature_f import (
    CELL_COUNT,
    FEATURE_F_NAMES,
    extract_feature_f_from_path,
    feature_f_cell_intersections,
    feature_f_geometry,
    measure_frame_pair_change,
    summarize_feature_f,
)


class FeatureFPeripheralChangeTests(unittest.TestCase):
    def test_geometry_expands_from_the_box_before_clipping(self) -> None:
        geometry = feature_f_geometry((20, 10, 10, 20))
        np.testing.assert_allclose(geometry, (10.0, 7.0, 40.0, 32.0))
        wide_geometry = feature_f_geometry((20, 10, 30, 20))
        np.testing.assert_allclose(wide_geometry, (18.0, 7.0, 52.0, 32.0))

    def test_grid_is_divided_before_image_intersection(self) -> None:
        bounds, valid, geometry = feature_f_cell_intersections(
            (0, 10, 8, 20),
            (40, 40),
        )

        np.testing.assert_allclose(geometry, (-11.0, 7.0, 19.0, 32.0))
        self.assertFalse(valid[0])
        self.assertTrue(valid[1])
        self.assertEqual(tuple(bounds[1]), (0, 7, 4, 13))
        self.assertFalse(valid[4])
        self.assertTrue(valid[5])

    def test_change_threshold_is_strict_and_uses_same_image_coordinates(self) -> None:
        previous = np.zeros((50, 50), dtype=np.uint8)
        exactly_threshold = np.full((50, 50), 12, dtype=np.uint8)
        over_threshold = np.full((50, 50), 13, dtype=np.uint8)
        box = (20, 10, 10, 20)

        ratios_at_threshold, valid, counts, _, _ = measure_frame_pair_change(
            previous, exactly_threshold, box
        )
        ratios_over_threshold, _, _, _, _ = measure_frame_pair_change(
            previous, over_threshold, box
        )

        self.assertTrue(np.all(valid))
        self.assertTrue(np.all(counts > 0))
        np.testing.assert_array_equal(ratios_at_threshold, np.zeros(CELL_COUNT))
        np.testing.assert_array_equal(ratios_over_threshold, np.ones(CELL_COUNT))

    def test_box_shorter_than_sixteen_pixels_is_missing(self) -> None:
        frame = np.zeros((40, 40), dtype=np.uint8)

        ratios, valid, counts, bounds, _ = measure_frame_pair_change(
            frame, frame, (10, 10, 10, 15)
        )

        np.testing.assert_array_equal(ratios, np.zeros(CELL_COUNT))
        self.assertFalse(np.any(valid))
        np.testing.assert_array_equal(counts, np.zeros(CELL_COUNT))
        np.testing.assert_array_equal(bounds, np.full((CELL_COUNT, 4), -1))

        _, wide_valid, _, _, _ = measure_frame_pair_change(
            frame, frame, (5, 10, 30, 20)
        )
        self.assertTrue(np.all(wide_valid))

    def test_summary_uses_each_cells_own_valid_pairs(self) -> None:
        values = np.zeros((3, CELL_COUNT), dtype=np.float32)
        valid = np.zeros((3, CELL_COUNT), dtype=bool)
        pixels = np.zeros((3, CELL_COUNT), dtype=np.int32)
        values[[0, 2], 0] = [0.2, 0.6]
        valid[[0, 2], 0] = True
        pixels[[0, 2], 0] = [20, 30]
        values[1, 1] = 0.5
        valid[1, 1] = True
        pixels[1, 1] = 12

        result = summarize_feature_f(
            cell_change_ratios=values,
            cell_valid=valid,
            cell_pixel_counts=pixels,
            pair_valid=np.array([True, True, True]),
            valid_region_frames=4,
            eligible_region_pairs=3,
            small_height_pair_count=0,
            frame_count=4,
        )

        self.assertEqual(result.vector.shape, (32,))
        self.assertEqual(len(FEATURE_F_NAMES), 32)
        np.testing.assert_allclose(result.vector[:4], [0.4, 0.2, 0.5, 0.0])
        np.testing.assert_array_equal(result.vector[4:], np.zeros(28))
        self.assertEqual(result.quality.cell_observation_counts[:2], (2, 1))
        self.assertEqual(result.quality.cell_mean_intersection_pixels[:2], (25.0, 12.0))
        self.assertFalse(result.quality.cell_statistics_valid[2])

    def test_missing_measurements_are_zero_filled_and_flagged(self) -> None:
        shape = (2, CELL_COUNT)
        result = summarize_feature_f(
            cell_change_ratios=np.zeros(shape, dtype=np.float32),
            cell_valid=np.zeros(shape, dtype=bool),
            cell_pixel_counts=np.zeros(shape, dtype=np.int32),
            pair_valid=np.zeros(2, dtype=bool),
            valid_region_frames=0,
            eligible_region_pairs=0,
            small_height_pair_count=0,
            frame_count=3,
        )

        np.testing.assert_array_equal(result.vector, np.zeros(32))
        self.assertFalse(any(result.quality.cell_statistics_valid))
        self.assertEqual(result.quality.valid_feature_pairs, 0)


class FeatureFRealVideoIntegrationTests(unittest.TestCase):
    def test_extracts_a_finite_vector_from_one_kth_clip(self) -> None:
        video_path = Path("data/raw/handwaving/person01_handwaving_d1.mp4")
        if not video_path.exists():
            self.skipTest("local KTH dataset is not available")

        result, diagnostics, video = extract_feature_f_from_path(video_path)

        self.assertEqual(result.vector.shape, (32,))
        self.assertTrue(np.all(np.isfinite(result.vector)))
        self.assertGreater(result.quality.valid_feature_pairs, 0)
        self.assertEqual(diagnostics.cell_change_ratios.shape, (video.pair_count, 16))

    def test_vector_does_not_change_when_the_same_video_is_renamed(self) -> None:
        video_path = Path("data/raw/boxing/person01_boxing_d1.mp4")
        if not video_path.exists():
            self.skipTest("local KTH dataset is not available")

        original, _, _ = extract_feature_f_from_path(video_path)
        with tempfile.TemporaryDirectory() as temporary_directory:
            renamed = Path(temporary_directory) / "unrelated_label_and_person.mp4"
            shutil.copyfile(video_path, renamed)
            copied, _, _ = extract_feature_f_from_path(renamed)

        np.testing.assert_array_equal(original.vector, copied.vector)
        self.assertEqual(original.quality, copied.quality)


if __name__ == "__main__":
    unittest.main()
