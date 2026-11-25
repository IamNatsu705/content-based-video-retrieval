"""Trích xuất nhóm F: thay đổi ảnh quanh vùng người (32 chiều)."""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

import cv2
import numpy as np

from cbvr.preprocessing.person_region import PersonRegions, estimate_person_regions
from cbvr.preprocessing.video_reader import GrayVideo, load_gray_video


GRID_ROWS: Final[int] = 4
GRID_COLUMNS: Final[int] = 4
CELL_COUNT: Final[int] = GRID_ROWS * GRID_COLUMNS
CHANGE_THRESHOLD: Final[int] = 12
MIN_BOX_HEIGHT: Final[int] = 16
FEATURE_F_DIMENSION: Final[int] = 32


FEATURE_F_NAMES: Final[tuple[str, ...]] = tuple(
    f"cell_{row}_{column}_change_ratio_{statistic}"
    for row in range(GRID_ROWS)
    for column in range(GRID_COLUMNS)
    for statistic in ("mean", "std")
)


@dataclass(frozen=True, slots=True)
class FeatureFQuality:
    """Độ phủ phép đo; các trường này không thuộc vector F."""

    frame_count: int
    pair_count: int
    valid_region_frames: int
    eligible_region_pairs: int
    valid_feature_pairs: int
    region_frame_ratio: float
    eligible_region_pair_ratio: float
    feature_pair_ratio: float
    small_height_pair_count: int
    cell_observation_counts: tuple[int, ...]
    cell_observation_ratios: tuple[float, ...]
    cell_statistics_valid: tuple[bool, ...]
    cell_mean_intersection_pixels: tuple[float, ...]
    cell_min_intersection_pixels: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class FeatureFResult:
    """Vector F cùng metadata chất lượng tách biệt."""

    vector: np.ndarray
    quality: FeatureFQuality

    def __post_init__(self) -> None:
        values = np.asarray(self.vector)
        if values.shape != (FEATURE_F_DIMENSION,):
            raise ValueError("feature F vector must have shape (32,)")
        if not np.all(np.isfinite(values)):
            raise ValueError("feature F vector must contain finite values")

    def named_values(self) -> dict[str, float]:
        return {
            name: float(value)
            for name, value in zip(FEATURE_F_NAMES, self.vector, strict=True)
        }

    def to_dict(self) -> dict[str, object]:
        return {
            "group": "F",
            "dimension": FEATURE_F_DIMENSION,
            "vector": [float(value) for value in self.vector],
            "named_values": self.named_values(),
            "quality": asdict(self.quality),
        }


@dataclass(frozen=True, slots=True)
class FeatureFDiagnostics:
    """Miền ngoại vi và phép đo từng cặp phục vụ kiểm thử/trực quan hóa."""

    regions: PersonRegions
    pair_valid: np.ndarray
    cell_change_ratios: np.ndarray
    cell_valid: np.ndarray
    cell_pixel_counts: np.ndarray
    geometry_bounds: np.ndarray


def feature_f_geometry(
    box: np.ndarray | tuple[int, int, int, int],
) -> tuple[float, float, float, float]:
    """Trả miền hình học F ``(left, top, right, bottom)`` trước khi cắt biên."""

    x, y, width, height = (float(value) for value in box)
    if width <= 0 or height <= 0:
        raise ValueError("box width and height must be positive")
    center_x = x + width / 2.0
    region_width = max(1.5 * height, width + 0.2 * height)
    return (
        center_x - region_width / 2.0,
        y - 0.15 * height,
        center_x + region_width / 2.0,
        y + 1.10 * height,
    )


def _pixel_interval(lower: float, upper: float, limit: int) -> tuple[int, int]:
    """Đổi khoảng liên tục thành chỉ số pixel có tâm nằm trong khoảng đó."""

    start = int(np.ceil(lower - 0.5))
    stop = int(np.ceil(upper - 0.5))
    return max(0, min(limit, start)), max(0, min(limit, stop))


def feature_f_cell_intersections(
    box: np.ndarray | tuple[int, int, int, int],
    image_shape: tuple[int, int],
) -> tuple[np.ndarray, np.ndarray, tuple[float, float, float, float]]:
    """Chia 4×4 trước, rồi trả phần giao ảnh của từng ô theo row-major."""

    image_height, image_width = image_shape
    if image_height <= 0 or image_width <= 0:
        raise ValueError("image_shape must be positive")
    left, top, right, bottom = feature_f_geometry(box)
    x_edges = np.linspace(left, right, GRID_COLUMNS + 1)
    y_edges = np.linspace(top, bottom, GRID_ROWS + 1)
    bounds = np.full((CELL_COUNT, 4), -1, dtype=np.int32)
    valid = np.zeros(CELL_COUNT, dtype=bool)
    for row in range(GRID_ROWS):
        y0, y1 = _pixel_interval(y_edges[row], y_edges[row + 1], image_height)
        for column in range(GRID_COLUMNS):
            x0, x1 = _pixel_interval(
                x_edges[column], x_edges[column + 1], image_width
            )
            cell = row * GRID_COLUMNS + column
            if x1 <= x0 or y1 <= y0:
                continue
            bounds[cell] = (x0, y0, x1, y1)
            valid[cell] = True
    return bounds, valid, (left, top, right, bottom)


def measure_frame_pair_change(
    previous: np.ndarray,
    current: np.ndarray,
    box: np.ndarray | tuple[int, int, int, int],
    *,
    threshold: int = CHANGE_THRESHOLD,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, tuple[float, float, float, float]]:
    """Đo tỷ lệ ``absdiff > threshold`` tại cùng tọa độ ảnh trong 16 ô F."""

    if previous.shape != current.shape or previous.ndim != 2:
        raise ValueError("frame pair must contain same-sized grayscale images")
    if previous.dtype != np.uint8 or current.dtype != np.uint8:
        raise ValueError("frame pair must use uint8 pixels")
    if threshold < 0:
        raise ValueError("threshold must be non-negative")

    box_height = int(box[3])
    if box_height < MIN_BOX_HEIGHT:
        geometry = feature_f_geometry(box)
        return (
            np.zeros(CELL_COUNT, dtype=np.float32),
            np.zeros(CELL_COUNT, dtype=bool),
            np.zeros(CELL_COUNT, dtype=np.int32),
            np.full((CELL_COUNT, 4), -1, dtype=np.int32),
            geometry,
        )

    bounds, valid, geometry = feature_f_cell_intersections(box, previous.shape)
    ratios = np.zeros(CELL_COUNT, dtype=np.float32)
    pixel_counts = np.zeros(CELL_COUNT, dtype=np.int32)
    difference = cv2.absdiff(previous, current)
    for cell in np.flatnonzero(valid):
        x0, y0, x1, y1 = bounds[cell]
        cell_difference = difference[y0:y1, x0:x1]
        pixel_counts[cell] = cell_difference.size
        ratios[cell] = float(np.mean(cell_difference > threshold))
    return ratios, valid, pixel_counts, bounds, geometry


def summarize_feature_f(
    *,
    cell_change_ratios: np.ndarray,
    cell_valid: np.ndarray,
    cell_pixel_counts: np.ndarray,
    pair_valid: np.ndarray,
    valid_region_frames: int,
    eligible_region_pairs: int,
    small_height_pair_count: int,
    frame_count: int,
) -> FeatureFResult:
    """Tổng hợp 16 chuỗi tỷ lệ thành mean/std row-major của vector F."""

    pair_count = max(0, frame_count - 1)
    expected = (pair_count, CELL_COUNT)
    if cell_change_ratios.shape != expected:
        raise ValueError("cell_change_ratios must have shape (T-1,16)")
    if cell_valid.shape != expected:
        raise ValueError("cell_valid must have shape (T-1,16)")
    if cell_pixel_counts.shape != expected:
        raise ValueError("cell_pixel_counts must have shape (T-1,16)")
    if pair_valid.shape != (pair_count,):
        raise ValueError("pair_valid must have shape (T-1,)")

    vector = np.zeros(FEATURE_F_DIMENSION, dtype=np.float32)
    counts: list[int] = []
    ratios: list[float] = []
    valid_flags: list[bool] = []
    mean_pixels: list[float] = []
    min_pixels: list[int] = []
    for cell in range(CELL_COUNT):
        flags = cell_valid[:, cell]
        observations = cell_change_ratios[flags, cell]
        pixels = cell_pixel_counts[flags, cell]
        count = int(observations.size)
        counts.append(count)
        ratios.append(count / pair_count if pair_count else 0.0)
        valid_flags.append(count > 0)
        mean_pixels.append(float(np.mean(pixels)) if count else 0.0)
        min_pixels.append(int(np.min(pixels)) if count else 0)
        if count:
            vector[2 * cell] = float(np.mean(observations))
            vector[2 * cell + 1] = float(np.std(observations, ddof=0))

    valid_feature_pairs = int(np.count_nonzero(pair_valid))
    quality = FeatureFQuality(
        frame_count=frame_count,
        pair_count=pair_count,
        valid_region_frames=valid_region_frames,
        eligible_region_pairs=eligible_region_pairs,
        valid_feature_pairs=valid_feature_pairs,
        region_frame_ratio=(valid_region_frames / frame_count if frame_count else 0.0),
        eligible_region_pair_ratio=(
            eligible_region_pairs / pair_count if pair_count else 0.0
        ),
        feature_pair_ratio=(valid_feature_pairs / pair_count if pair_count else 0.0),
        small_height_pair_count=small_height_pair_count,
        cell_observation_counts=tuple(counts),
        cell_observation_ratios=tuple(ratios),
        cell_statistics_valid=tuple(valid_flags),
        cell_mean_intersection_pixels=tuple(mean_pixels),
        cell_min_intersection_pixels=tuple(min_pixels),
    )
    return FeatureFResult(vector=vector, quality=quality)


def extract_feature_f(video: GrayVideo) -> tuple[FeatureFResult, FeatureFDiagnostics]:
    """Trích xuất F chỉ từ frame và hộp người suy ra từ nội dung video."""

    regions = estimate_person_regions(video.frames)
    pair_count = video.pair_count
    cell_ratios = np.zeros((pair_count, CELL_COUNT), dtype=np.float32)
    cell_valid = np.zeros((pair_count, CELL_COUNT), dtype=bool)
    cell_pixel_counts = np.zeros((pair_count, CELL_COUNT), dtype=np.int32)
    pair_valid = np.zeros(pair_count, dtype=bool)
    geometry_bounds = np.full((pair_count, 4), np.nan, dtype=np.float32)
    eligible_region_pairs = 0
    small_height_pair_count = 0

    for index, previous, current in video.frame_pairs():
        if not regions.valid[index]:
            continue
        box = regions.boxes[index]
        if int(box[3]) < MIN_BOX_HEIGHT:
            small_height_pair_count += 1
            continue
        eligible_region_pairs += 1
        ratios, valid, pixels, _, geometry = measure_frame_pair_change(
            previous,
            current,
            box,
        )
        cell_ratios[index] = ratios
        cell_valid[index] = valid
        cell_pixel_counts[index] = pixels
        pair_valid[index] = bool(np.any(valid))
        geometry_bounds[index] = geometry

    result = summarize_feature_f(
        cell_change_ratios=cell_ratios,
        cell_valid=cell_valid,
        cell_pixel_counts=cell_pixel_counts,
        pair_valid=pair_valid,
        valid_region_frames=int(np.count_nonzero(regions.valid)),
        eligible_region_pairs=eligible_region_pairs,
        small_height_pair_count=small_height_pair_count,
        frame_count=video.frame_count,
    )
    diagnostics = FeatureFDiagnostics(
        regions=regions,
        pair_valid=pair_valid,
        cell_change_ratios=cell_ratios,
        cell_valid=cell_valid,
        cell_pixel_counts=cell_pixel_counts,
        geometry_bounds=geometry_bounds,
    )
    return result, diagnostics


def extract_feature_f_from_path(
    video_path: str | Path,
) -> tuple[FeatureFResult, FeatureFDiagnostics, GrayVideo]:
    """Đọc file rồi trích F; tên/đường dẫn không tham gia phép đo."""

    video = load_gray_video(video_path)
    result, diagnostics = extract_feature_f(video)
    return result, diagnostics, video
