"""Ước lượng mặt nạ người và hộp bao chỉ từ nội dung video.

KTH có máy quay gần như cố định. Bộ tách vùng kết hợp thay đổi giữa các khung hình
liền kề (hạt chuyển động) với sai khác mức xám so với nền ước lượng theo từng
hàng ảnh. Hạt chuyển động ngăn các cấu trúc nền tĩnh bị chọn làm người; thành
phần mức xám giúp khôi phục phần thân ít chuyển động.
"""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True, slots=True)
class PersonRegionConfig:
    """Tham số cố định của phép tách vùng người."""

    min_motion_threshold: int = 6
    min_appearance_threshold: int = 8
    min_area_fraction: float = 0.0015
    min_box_height: int = 20
    max_box_aspect_ratio: float = 1.5
    smoothing_radius: int = 2


@dataclass(frozen=True, slots=True)
class PersonRegions:
    """Mặt nạ và hộp bao người cho toàn bộ khung hình.

    ``boxes`` có dạng ``(T, 4)`` theo thứ tự ``x, y, width, height``. Hàng
    không hợp lệ mang giá trị -1 và được phân biệt bằng ``valid``.
    """

    masks: np.ndarray
    boxes: np.ndarray
    valid: np.ndarray

    def __post_init__(self) -> None:
        if self.masks.ndim != 3 or self.masks.dtype != np.bool_:
            raise ValueError("masks must be a boolean array with shape (T,H,W)")
        if self.boxes.shape != (self.masks.shape[0], 4):
            raise ValueError("boxes must have shape (T,4)")
        if self.valid.shape != (self.masks.shape[0],):
            raise ValueError("valid must have shape (T,)")


def _threshold_with_floor(image: np.ndarray, floor: int) -> np.ndarray:
    """Ngưỡng Otsu nhưng không thấp hơn ngưỡng nhiễu cố định."""

    otsu, _ = cv2.threshold(
        image,
        0,
        255,
        cv2.THRESH_BINARY | cv2.THRESH_OTSU,
    )
    threshold = max(float(floor), float(otsu))
    return image > threshold


def _motion_seed(frames: np.ndarray, index: int, floor: int) -> np.ndarray:
    """Tạo hạt chuyển động từ khung hình trước và sau gần nhất."""

    current = frames[index]
    differences: list[np.ndarray] = []
    if index > 0:
        differences.append(cv2.absdiff(current, frames[index - 1]))
    if index + 1 < frames.shape[0]:
        differences.append(cv2.absdiff(current, frames[index + 1]))

    if not differences:
        return np.zeros_like(current, dtype=bool)

    motion = differences[0]
    for difference in differences[1:]:
        motion = np.maximum(motion, difference)
    motion = cv2.GaussianBlur(motion, (5, 5), 0)
    seed = _threshold_with_floor(motion, floor).astype(np.uint8) * 255
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    seed = cv2.morphologyEx(seed, cv2.MORPH_OPEN, kernel)
    seed = cv2.dilate(seed, kernel, iterations=1)
    return seed > 0


def _appearance_mask(frame: np.ndarray, floor: int) -> np.ndarray:
    """Tìm điểm ảnh khác nền cục bộ ước lượng bằng trung vị từng hàng."""

    row_background = np.median(frame, axis=1, keepdims=True)
    residual = np.abs(frame.astype(np.float32) - row_background).astype(np.uint8)
    residual = cv2.GaussianBlur(residual, (3, 3), 0)
    appearance = _threshold_with_floor(residual, floor).astype(np.uint8) * 255
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    appearance = cv2.morphologyEx(appearance, cv2.MORPH_CLOSE, kernel)
    return appearance > 0


def _select_seeded_components(
    appearance: np.ndarray,
    seed: np.ndarray,
) -> np.ndarray:
    """Giữ thành phần ngoại hình giao với lân cận của hạt chuyển động."""

    support_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    support = cv2.dilate(
        seed.astype(np.uint8) * 255,
        support_kernel,
        iterations=2,
    ) > 0
    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        appearance.astype(np.uint8),
        connectivity=8,
    )
    selected = np.zeros_like(seed, dtype=bool)
    for label in range(1, count):
        area = int(stats[label, cv2.CC_STAT_AREA])
        if area < 4:
            continue
        component = labels == label
        if np.any(component & support):
            selected |= component

    selected |= seed
    mask = selected.astype(np.uint8) * 255
    close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_kernel)
    mask = cv2.dilate(
        mask,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)),
        iterations=1,
    )
    return mask > 0


def _largest_seeded_component(mask: np.ndarray, seed: np.ndarray) -> np.ndarray:
    """Chọn thành phần có giao lớn nhất với hạt chuyển động."""

    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        mask.astype(np.uint8),
        connectivity=8,
    )
    best_label = 0
    best_score = -1
    for label in range(1, count):
        component = labels == label
        overlap = int(np.count_nonzero(component & seed))
        area = int(stats[label, cv2.CC_STAT_AREA])
        score = overlap * (mask.size + 1) + area
        if overlap > 0 and score > best_score:
            best_score = score
            best_label = label
    if best_label == 0:
        return np.zeros_like(mask, dtype=bool)
    return labels == best_label


def _smooth_valid_boxes(
    boxes: np.ndarray,
    valid: np.ndarray,
    radius: int,
) -> np.ndarray:
    """Lọc trung vị theo thời gian nhưng không nội suy khung hình không hợp lệ."""

    if radius <= 0:
        return boxes
    smoothed = boxes.copy()
    for index in np.flatnonzero(valid):
        start = max(0, int(index) - radius)
        stop = min(boxes.shape[0], int(index) + radius + 1)
        neighbours = boxes[start:stop][valid[start:stop]]
        if neighbours.size:
            smoothed[index] = np.rint(np.median(neighbours, axis=0)).astype(
                np.int32
            )
    return smoothed


def estimate_person_regions(
    frames: np.ndarray,
    config: PersonRegionConfig | None = None,
) -> PersonRegions:
    """Ước lượng mặt nạ người và hộp bao cho chuỗi khung hình ảnh xám."""

    if frames.ndim != 3 or frames.dtype != np.uint8:
        raise ValueError("frames must be uint8 with shape (T,H,W)")
    if frames.shape[0] < 2:
        raise ValueError("at least two frames are required")

    settings = config or PersonRegionConfig()
    frame_count, height, width = frames.shape
    min_area = max(1, int(round(settings.min_area_fraction * height * width)))
    masks = np.zeros((frame_count, height, width), dtype=bool)
    boxes = np.full((frame_count, 4), -1, dtype=np.int32)
    valid = np.zeros(frame_count, dtype=bool)

    for index, frame in enumerate(frames):
        seed = _motion_seed(frames, index, settings.min_motion_threshold)
        if np.count_nonzero(seed) < min_area:
            continue
        appearance = _appearance_mask(frame, settings.min_appearance_threshold)
        candidate = _select_seeded_components(appearance, seed)
        person = _largest_seeded_component(candidate, seed)
        points = cv2.findNonZero(person.astype(np.uint8))
        if points is None or len(points) < min_area:
            continue
        x, y, box_width, box_height = cv2.boundingRect(points)
        if box_height < settings.min_box_height:
            continue
        if box_width / box_height > settings.max_box_aspect_ratio:
            continue
        masks[index] = person
        boxes[index] = (x, y, box_width, box_height)
        valid[index] = True

    boxes = _smooth_valid_boxes(boxes, valid, settings.smoothing_radius)
    return PersonRegions(masks=masks, boxes=boxes, valid=valid)
