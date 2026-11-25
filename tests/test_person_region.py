"""Unit tests for content-only person-region estimation."""

import unittest

import numpy as np

from cbvr.preprocessing.person_region import estimate_person_regions


class PersonRegionTests(unittest.TestCase):
    def test_tracks_a_moving_dark_person_on_static_background(self) -> None:
        frames = np.full((8, 64, 80), 180, dtype=np.uint8)
        for index in range(frames.shape[0]):
            x = 18 + index
            frames[index, 14:54, x : x + 12] = 35
            frames[index, 22:25, x + 2 : x + 10] = 90

        regions = estimate_person_regions(frames)

        self.assertGreaterEqual(int(np.count_nonzero(regions.valid)), 6)
        valid_boxes = regions.boxes[regions.valid]
        self.assertTrue(np.all(valid_boxes[:, 2] > 0))
        self.assertTrue(np.all(valid_boxes[:, 3] >= 30))
        self.assertGreater(
            float(np.mean(regions.masks[regions.valid])),
            0.01,
        )

    def test_rejects_static_scene_without_motion_seed(self) -> None:
        frames = np.full((4, 32, 32), 128, dtype=np.uint8)
        regions = estimate_person_regions(frames)
        self.assertFalse(np.any(regions.valid))
        self.assertTrue(np.all(regions.boxes == -1))

    def test_rejects_wide_horizontal_motion_that_is_not_person_shaped(self) -> None:
        frames = np.full((3, 64, 80), 180, dtype=np.uint8)
        frames[1, 30:38, 5:70] = 30
        regions = estimate_person_regions(frames)
        self.assertFalse(regions.valid[1])


if __name__ == "__main__":
    unittest.main()
