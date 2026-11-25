"""Các phép optical-flow dùng chung cho các nhóm đặc trưng chuyển động."""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True, slots=True)
class FarnebackConfig:
    """Tham số optical flow cố định, không phụ thuộc nhãn video."""

    pyr_scale: float = 0.5
    levels: int = 3
    winsize: int = 15
    iterations: int = 3
    poly_n: int = 5
    poly_sigma: float = 1.2
    flags: int = 0
    min_body_pixels: int = 12
    background_dilation_size: int = 9


def calculate_dense_flow(
    previous: np.ndarray,
    current: np.ndarray,
    config: FarnebackConfig,
) -> np.ndarray:
    """Tính flow dày từ frame trước sang frame hiện tại."""

    if previous.shape != current.shape or previous.ndim != 2:
        raise ValueError("flow frames must be grayscale arrays with equal shape")
    return cv2.calcOpticalFlowFarneback(
        previous,
        current,
        None,
        config.pyr_scale,
        config.levels,
        config.winsize,
        config.iterations,
        config.poly_n,
        config.poly_sigma,
        config.flags,
    )


def middle_body_mask(mask: np.ndarray, box: np.ndarray) -> np.ndarray:
    """Lấy pixel người nằm trong dải 25–65% chiều cao hộp."""

    x, y, width, height = (int(value) for value in box)
    middle_top = max(0, int(round(y + 0.25 * height)))
    middle_bottom = min(mask.shape[0], int(round(y + 0.65 * height)))
    left = max(0, x)
    right = min(mask.shape[1], x + width)
    middle = np.zeros_like(mask, dtype=bool)
    middle[middle_top:middle_bottom, left:right] = True
    return middle & mask


def estimate_body_flow(
    flow: np.ndarray,
    mask: np.ndarray,
    box: np.ndarray,
    config: FarnebackConfig,
) -> np.ndarray | None:
    """Trung vị flow vùng giữa người, hoặc ``None`` khi không đủ pixel."""

    body_mask = middle_body_mask(mask, box)
    if np.count_nonzero(body_mask) < config.min_body_pixels:
        return None
    value = np.median(flow[body_mask], axis=0).astype(np.float32)
    return value if np.all(np.isfinite(value)) else None


def estimate_background_flow(
    flow: np.ndarray,
    person_mask: np.ndarray,
    config: FarnebackConfig,
) -> np.ndarray | None:
    """Trung vị flow nền sau khi loại lân cận biên người."""

    size = config.background_dilation_size
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    expanded = cv2.dilate(
        person_mask.astype(np.uint8) * 255,
        kernel,
        iterations=1,
    ) > 0
    background_mask = ~expanded
    if np.count_nonzero(background_mask) < config.min_body_pixels:
        return None
    value = np.median(flow[background_mask], axis=0).astype(np.float32)
    return value if np.all(np.isfinite(value)) else None
