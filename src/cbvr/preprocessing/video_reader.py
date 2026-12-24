
"""Đọc video và chuyển thành chuỗi khung hình ảnh xám.

Mỗi lần gọi chỉ giải mã một video. Các khung hình được giữ nguyên
thứ tự đọc, không loại bỏ khung hình và không thay đổi FPS.
"""

from contextlib import contextmanager
from dataclasses import dataclass, field
from math import isclose, isfinite
from pathlib import Path
from typing import Iterator

import cv2
import numpy as np


DEFAULT_FPS = 25.0
FPS_TOLERANCE = 0.01


class VideoReadError(ValueError):
    """Lỗi phát sinh khi không thể đọc video hợp lệ."""


@dataclass(frozen=True, slots=True)
class GrayVideo:
    """Lưu một video dưới dạng mảng khung hình ảnh xám."""

    frames: np.ndarray
    fps: float
    preprocessing: dict[str, object] = field(default_factory=dict)

    @property
    def frame_count(self) -> int:
        """Số khung hình của video."""
        return self.frames.shape[0]

    @property
    def pair_count(self) -> int:
        """Số cặp khung hình liên tiếp."""
        return self.frame_count - 1

    def frame_pairs(
        self,
    ) -> Iterator[tuple[int, np.ndarray, np.ndarray]]:
        """Duyệt lần lượt các cặp khung hình liên tiếp."""
        for index in range(self.pair_count):
            yield index, self.frames[index], self.frames[index + 1]


def _to_grayscale(frame: np.ndarray, index: int) -> np.ndarray:
    """Chuyển một khung hình về ảnh xám kiểu ``uint8``."""

    if frame.size == 0:
        raise VideoReadError(f"Empty frame at index {index}")

    if frame.dtype != np.uint8:
        raise VideoReadError(
            f"Invalid frame dtype at index {index}: {frame.dtype}"
        )

    if frame.ndim == 2:
        return frame

    if frame.ndim != 3 or frame.shape[2] not in (3, 4):
        raise VideoReadError(f"Unsupported frame shape at index {index}: {frame.shape}")

    code = cv2.COLOR_BGR2GRAY if frame.shape[2] == 3 else cv2.COLOR_BGRA2GRAY
    try:
        return cv2.cvtColor(frame, code)
    except cv2.error as exc:
        raise VideoReadError(f"Cannot convert frame {index} to grayscale") from exc


def _gray_frames(capture: cv2.VideoCapture, path: Path) -> Iterator[np.ndarray]:
    expected_shape = None
    index = 0
    while True:
        success, frame = capture.read()
        if not success:
            return
        if frame is None:
            raise VideoReadError(f"Empty decoded frame at index {index}: {path}")
        gray = _to_grayscale(frame, index)
        if expected_shape is None:
            expected_shape = gray.shape
        elif gray.shape != expected_shape:
            raise VideoReadError(f"Frame size changed at index {index}: {path}")
        yield gray
        index += 1


@contextmanager
def open_gray_frames(video_path: str | Path) -> Iterator[tuple[float, Iterator[np.ndarray]]]:
    """Mở video, trả FPS và từng ảnh xám cùng kích thước, rồi đóng tệp khi đọc xong."""
    path = Path(video_path)
    if not path.is_file():
        raise VideoReadError(f"Video file not found: {path}")
    capture = cv2.VideoCapture(str(path))
    try:
        if not capture.isOpened():
            raise VideoReadError(f"Cannot open video: {path}")
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        if not isfinite(fps) or fps <= 0:
            raise VideoReadError(f"Invalid video FPS: {path}")
        yield fps, _gray_frames(capture, path)
    finally:
        capture.release()


def load_gray_video(video_path: str | Path, *, expected_fps: float = DEFAULT_FPS) -> GrayVideo:
    """Đọc mọi khung hình của video trong kho theo FPS yêu cầu."""
    if not isfinite(expected_fps) or expected_fps <= 0:
        raise ValueError("expected_fps must be positive and finite")

    with open_gray_frames(video_path) as (fps, source_frames):
        if not isclose(fps, expected_fps, rel_tol=0.0, abs_tol=FPS_TOLERANCE):
            raise VideoReadError(f"Unexpected FPS {fps:g}, expected {expected_fps:g}: {video_path}")
        frames = list(source_frames)
    if len(frames) < 2:
        raise VideoReadError(f"At least 2 frames required, got {len(frames)}: {video_path}")
    return GrayVideo(np.stack(frames), fps)
