
"""Đọc video và chuyển thành chuỗi frame ảnh xám.

Mỗi lần gọi chỉ giải mã một video. Các frame được giữ nguyên
thứ tự đọc, không loại bỏ frame và không thay đổi FPS.
"""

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
    """Lưu một video dưới dạng mảng frame ảnh xám."""

    frames: np.ndarray
    fps: float
    preprocessing: dict[str, object] = field(default_factory=dict)

    @property
    def frame_count(self) -> int:
        """Số frame của video."""
        return self.frames.shape[0]

    @property
    def pair_count(self) -> int:
        """Số cặp frame liên tiếp."""
        return self.frame_count - 1

    def frame_pairs(
        self,
    ) -> Iterator[tuple[int, np.ndarray, np.ndarray]]:
        """Duyệt lần lượt các cặp frame liên tiếp."""
        for index in range(self.pair_count):
            yield index, self.frames[index], self.frames[index + 1]


def _to_grayscale(frame: np.ndarray, index: int) -> np.ndarray:
    """Chuyển một frame về ảnh xám uint8."""

    if frame.size == 0:
        raise VideoReadError(f"Empty frame at index {index}")

    if frame.dtype != np.uint8:
        raise VideoReadError(
            f"Invalid frame dtype at index {index}: {frame.dtype}"
        )

    if frame.ndim == 2:
        return frame

    if frame.ndim == 3:
        channels = frame.shape[2]

        if channels == 3:
            color_code = cv2.COLOR_BGR2GRAY
        elif channels == 4:
            color_code = cv2.COLOR_BGRA2GRAY
        else:
            raise VideoReadError(
                f"Unsupported frame shape at index {index}: {frame.shape}"
            )

        try:
            return cv2.cvtColor(frame, color_code)
        except cv2.error as exc:
            raise VideoReadError(
                f"Cannot convert frame {index} to grayscale"
            ) from exc

    raise VideoReadError(
        f"Unsupported frame shape at index {index}: {frame.shape}"
    )


def load_gray_video(
    video_path: str | Path,
    *,
    expected_fps: float = DEFAULT_FPS,
) -> GrayVideo:
    """Đọc video và trả về toàn bộ frame ảnh xám.

    Args:
        video_path: Đường dẫn tới video.
        expected_fps: FPS yêu cầu của hệ thống.

    Returns:
        GrayVideo chứa mảng (T, H, W) kiểu uint8 và FPS.

    Raises:
        ValueError: FPS cấu hình không hợp lệ.
        VideoReadError: File hoặc dữ liệu video không hợp lệ.
    """

    if not isfinite(expected_fps) or expected_fps <= 0:
        raise ValueError("expected_fps must be positive and finite")

    path = Path(video_path)

    if not path.is_file():
        raise VideoReadError(f"Video file not found: {path}")

    capture = cv2.VideoCapture(str(path))

    if not capture.isOpened():
        capture.release()
        raise VideoReadError(f"Cannot open video: {path}")

    try:
        fps = float(capture.get(cv2.CAP_PROP_FPS))

        if not isfinite(fps) or fps <= 0:
            raise VideoReadError(f"Invalid video FPS: {path}")

        if not isclose(
            fps,
            expected_fps,
            rel_tol=0.0,
            abs_tol=FPS_TOLERANCE,
        ):
            raise VideoReadError(
                f"Unexpected FPS {fps:g}, "
                f"expected {expected_fps:g}: {path}"
            )

        frames: list[np.ndarray] = []
        expected_shape: tuple[int, int] | None = None

        while True:
            success, frame = capture.read()

            if not success:
                break

            if frame is None:
                raise VideoReadError(
                    f"Empty decoded frame at index {len(frames)}: {path}"
                )

            gray = _to_grayscale(frame, index=len(frames))

            if expected_shape is None:
                expected_shape = gray.shape
            elif gray.shape != expected_shape:
                raise VideoReadError(
                    f"Frame size changed at index {len(frames)}: {path}"
                )

            frames.append(gray)

        if len(frames) < 2:
            raise VideoReadError(
                f"At least 2 frames required, got {len(frames)}: {path}"
            )

        return GrayVideo(
            frames=np.stack(frames, axis=0),
            fps=fps,
        )

    finally:
        capture.release()
