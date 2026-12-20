"""Query adaptation preserves the source clock and catalog-compatible pixels."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from cbvr.preprocessing.query_video import load_query_video
from cbvr.preprocessing.video_reader import VideoReadError, load_gray_video


class Capture:
    def __init__(self, count, fps, shape=(120, 160)):
        self.frames = iter(np.full(shape, i % 256, np.uint8) for i in range(count))
        self.fps = fps
        self.released = False

    def isOpened(self):
        return True

    def get(self, _property):
        return self.fps

    def read(self):
        value = next(self.frames, None)
        return value is not None, value

    def release(self):
        self.released = True


class QueryVideoTests(unittest.TestCase):
    def read(self, count, fps, shape=(120, 160)):
        capture = Capture(count, fps, shape)
        with tempfile.NamedTemporaryFile(suffix='.mp4') as file:
            with patch('cbvr.preprocessing.query_video.cv2.VideoCapture', return_value=capture):
                result = load_query_video(file.name)
        self.assertTrue(capture.released)
        return result

    def test_25fps_identity_keeps_every_pixel_and_frame(self):
        result = self.read(115, 25)
        np.testing.assert_array_equal(result.frames[:, 0, 0], np.arange(115))
        self.assertEqual(result.preprocessing['temporal_method'], 'identity')
        self.assertEqual(result.frames.shape, (115, 120, 160))

    def test_30fps_resampling_preserves_one_second_and_source_time(self):
        result = self.read(30, 30)
        np.testing.assert_array_equal(result.frames[:, 0, 0], np.floor(np.arange(25) * 30 / 25))
        self.assertEqual(result.frame_count, 25)
        self.assertEqual(result.fps, 25)

    def test_low_fps_repeats_frames_without_inventing_extra_duration(self):
        result = self.read(12, 10)
        self.assertEqual(result.frame_count, 30)
        np.testing.assert_array_equal(result.frames[:, 0, 0], np.floor(np.arange(30) * 10 / 25))
        self.assertAlmostEqual(result.preprocessing['source_duration_seconds'], 1.2)

    def test_short_and_long_queries_are_not_cropped_or_looped(self):
        for count in (10, 750):
            with self.subTest(count=count):
                result = self.read(count, 25)
                self.assertEqual(result.frame_count, count)
                self.assertEqual(int(result.frames[-1, 0, 0]), (count - 1) % 256)

    def test_resize_keeps_aspect_ratio_and_does_not_upscale(self):
        self.assertEqual(self.read(2, 25, (360, 640)).frames.shape, (2, 90, 160))
        self.assertEqual(self.read(2, 25, (60, 80)).frames.shape, (2, 60, 80))

    def test_invalid_fps_and_single_source_frame_are_rejected(self):
        for count, fps in [(10, 0), (10, float('nan')), (1, 10)]:
            with self.subTest(count=count, fps=fps), self.assertRaises(VideoReadError):
                self.read(count, fps)

    @unittest.skipUnless(Path('data/raw/boxing/person01_boxing_d1.mp4').exists(), 'requires KTH sample')
    def test_real_catalog_video_is_pixel_identical_after_query_adaptation(self):
        path = 'data/raw/boxing/person01_boxing_d1.mp4'
        np.testing.assert_array_equal(load_gray_video(path).frames, load_query_video(path).frames)


if __name__ == '__main__':
    unittest.main()
