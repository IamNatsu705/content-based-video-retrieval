"""Unit tests for the shared grayscale video reader."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from cbvr.preprocessing.video_reader import VideoReadError, load_gray_video


class _FakeCapture:
    def __init__(self, frames: list[np.ndarray], fps: float = 25.0) -> None:
        self._frames = iter(frames)
        self._fps = fps
        self.released = False

    def isOpened(self) -> bool:
        return True

    def get(self, property_id: int) -> float:
        if property_id == cv2.CAP_PROP_FPS:
            return self._fps
        return 0.0

    def read(self) -> tuple[bool, np.ndarray | None]:
        try:
            return True, next(self._frames)
        except StopIteration:
            return False, None

    def release(self) -> None:
        self.released = True


class VideoReaderTests(unittest.TestCase):
    def test_reads_color_frames_as_gray_and_preserves_pairs(self) -> None:
        frames = [
            np.full((8, 10, 3), 20, dtype=np.uint8),
            np.full((8, 10, 3), 40, dtype=np.uint8),
            np.full((8, 10, 3), 60, dtype=np.uint8),
        ]
        capture = _FakeCapture(frames)
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temporary:
            with patch(
                "cbvr.preprocessing.video_reader.cv2.VideoCapture",
                return_value=capture,
            ):
                video = load_gray_video(Path(temporary.name))

        self.assertEqual(video.frames.shape, (3, 8, 10))
        self.assertEqual(video.frames.dtype, np.uint8)
        self.assertEqual(video.frame_count, 3)
        self.assertEqual(video.pair_count, 2)
        self.assertEqual([item[0] for item in video.frame_pairs()], [0, 1])
        self.assertTrue(capture.released)

    def test_rejects_missing_file(self) -> None:
        with self.assertRaisesRegex(VideoReadError, "not found"):
            load_gray_video("definitely-missing-video.mp4")

    def test_rejects_unexpected_fps_and_releases_capture(self) -> None:
        capture = _FakeCapture([], fps=30.0)
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temporary:
            with patch(
                "cbvr.preprocessing.video_reader.cv2.VideoCapture",
                return_value=capture,
            ):
                with self.assertRaisesRegex(VideoReadError, "Unexpected FPS"):
                    load_gray_video(Path(temporary.name))
        self.assertTrue(capture.released)


if __name__ == "__main__":
    unittest.main()
