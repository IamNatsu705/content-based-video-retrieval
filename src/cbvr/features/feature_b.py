"""Trích xuất nhóm B: vị trí, hướng và cường độ cử động (120 chiều)."""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

import numpy as np

from cbvr.preprocessing.motion_flow import (
    FarnebackConfig,
    calculate_dense_flow,
    estimate_body_flow,
)
from cbvr.preprocessing.person_region import PersonRegions, estimate_person_regions
from cbvr.preprocessing.video_reader import GrayVideo, load_gray_video


GRID_ROWS: Final[int] = 6
GRID_COLUMNS: Final[int] = 2
DIRECTION_BINS: Final[int] = 8
CELL_COUNT: Final[int] = GRID_ROWS * GRID_COLUMNS
HISTOGRAM_DIMENSION: Final[int] = CELL_COUNT * DIRECTION_BINS
EPSILON: Final[float] = 1e-12


def _feature_names() -> tuple[str, ...]:
    histogram_names = tuple(
        f"row_{row}_col_{column}_direction_{direction}"
        for row in range(GRID_ROWS)
        for column in range(GRID_COLUMNS)
        for direction in range(DIRECTION_BINS)
    )
    magnitude_names = tuple(
        f"row_{row}_col_{column}_magnitude_{statistic}"
        for row in range(GRID_ROWS)
        for column in range(GRID_COLUMNS)
        for statistic in ("mean", "std")
    )
    return histogram_names + magnitude_names


FEATURE_B_NAMES: Final[tuple[str, ...]] = _feature_names()


@dataclass(frozen=True, slots=True)
class FeatureBQuality:
    """Độ phủ phép đo; các trường này không thuộc vector B."""

    frame_count: int
    pair_count: int
    valid_region_frames: int
    valid_motion_pairs: int
    region_frame_ratio: float
    motion_pair_ratio: float
    histogram_raw_mass: float
    histogram_valid: bool
    cell_observation_counts: tuple[int, ...]
    cell_observation_ratios: tuple[float, ...]
    cell_statistics_valid: tuple[bool, ...]


@dataclass(frozen=True, slots=True)
class FeatureBResult:
    """Vector B cùng metadata chất lượng tách biệt."""

    vector: np.ndarray
    quality: FeatureBQuality

    def __post_init__(self) -> None:
        vector = np.asarray(self.vector)
        if vector.shape != (120,):
            raise ValueError("feature B vector must have shape (120,)")
        if not np.all(np.isfinite(vector)):
            raise ValueError("feature B vector must contain finite values")

    def named_values(self) -> dict[str, float]:
        return {
            name: float(value)
            for name, value in zip(FEATURE_B_NAMES, self.vector, strict=True)
        }

    def to_dict(self) -> dict[str, object]:
        return {
            "group": "B",
            "dimension": 120,
            "vector": [float(value) for value in self.vector],
            "named_values": self.named_values(),
            "quality": asdict(self.quality),
        }


@dataclass(frozen=True, slots=True)
class FeatureBDiagnostics:
    """Quan sát trung gian phục vụ kiểm thử và trực quan hóa."""

    regions: PersonRegions
    pair_valid: np.ndarray
    cell_magnitudes: np.ndarray
    cell_valid: np.ndarray
    cell_mean_vectors: np.ndarray


def soft_direction_histogram(
    vectors: np.ndarray,
) -> np.ndarray:
    """Histogram 8 hướng với trọng số độ lớn và nội suy hai tâm kề."""

    values = np.asarray(vectors, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] != 2:
        raise ValueError("vectors must have shape (P,2)")
    histogram = np.zeros(DIRECTION_BINS, dtype=np.float64)
    if values.shape[0] == 0:
        return histogram

    magnitudes = np.linalg.norm(values, axis=1)
    usable = np.isfinite(values).all(axis=1) & np.isfinite(magnitudes)
    usable &= magnitudes > 0
    if not np.any(usable):
        return histogram

    angles = np.mod(np.arctan2(values[usable, 1], values[usable, 0]), 2 * np.pi)
    positions = angles * DIRECTION_BINS / (2 * np.pi)
    lower = np.floor(positions).astype(np.int64) % DIRECTION_BINS
    fraction = positions - np.floor(positions)
    upper = (lower + 1) % DIRECTION_BINS
    weights = magnitudes[usable]
    np.add.at(histogram, lower, weights * (1.0 - fraction))
    np.add.at(histogram, upper, weights * fraction)
    return histogram


def _accumulate_pair(
    histogram_sums: np.ndarray,
    vectors: np.ndarray,
    cells: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cộng một cặp frame vào 12 histogram và thống kê ô đã vector hóa."""

    magnitudes = np.linalg.norm(vectors, axis=1)
    angles = np.mod(np.arctan2(vectors[:, 1], vectors[:, 0]), 2 * np.pi)
    positions = angles * DIRECTION_BINS / (2 * np.pi)
    lower_floor = np.floor(positions)
    lower = lower_floor.astype(np.int64) % DIRECTION_BINS
    upper = (lower + 1) % DIRECTION_BINS
    fraction = positions - lower_floor
    flat_histogram = histogram_sums.reshape(-1)
    np.add.at(
        flat_histogram,
        cells * DIRECTION_BINS + lower,
        magnitudes * (1.0 - fraction),
    )
    np.add.at(
        flat_histogram,
        cells * DIRECTION_BINS + upper,
        magnitudes * fraction,
    )

    counts = np.bincount(cells, minlength=CELL_COUNT)
    valid = counts > 0
    magnitude_means = np.zeros(CELL_COUNT, dtype=np.float32)
    vector_means = np.zeros((CELL_COUNT, 2), dtype=np.float32)
    magnitude_sums = np.bincount(
        cells,
        weights=magnitudes,
        minlength=CELL_COUNT,
    )
    x_sums = np.bincount(cells, weights=vectors[:, 0], minlength=CELL_COUNT)
    y_sums = np.bincount(cells, weights=vectors[:, 1], minlength=CELL_COUNT)
    magnitude_means[valid] = magnitude_sums[valid] / counts[valid]
    vector_means[valid, 0] = x_sums[valid] / counts[valid]
    vector_means[valid, 1] = y_sums[valid] / counts[valid]
    return magnitude_means, valid, vector_means


def summarize_feature_b(
    *,
    histogram_sums: np.ndarray,
    cell_magnitudes: np.ndarray,
    cell_valid: np.ndarray,
    pair_valid: np.ndarray,
    valid_region_frames: int,
    frame_count: int,
) -> FeatureBResult:
    """Tổng hợp histogram và chuỗi cường độ thành vector B 120 chiều."""

    pair_count = max(0, frame_count - 1)
    if histogram_sums.shape != (CELL_COUNT, DIRECTION_BINS):
        raise ValueError("histogram_sums must have shape (12,8)")
    if cell_magnitudes.shape != (pair_count, CELL_COUNT):
        raise ValueError("cell_magnitudes must have shape (T-1,12)")
    if cell_valid.shape != (pair_count, CELL_COUNT):
        raise ValueError("cell_valid must have shape (T-1,12)")
    if pair_valid.shape != (pair_count,):
        raise ValueError("pair_valid must have shape (T-1,)")

    vector = np.zeros(120, dtype=np.float32)
    histogram_mass = float(np.sum(histogram_sums))
    if np.isfinite(histogram_mass) and histogram_mass > EPSILON:
        vector[:HISTOGRAM_DIMENSION] = (
            histogram_sums.reshape(-1) / histogram_mass
        )

    counts: list[int] = []
    ratios: list[float] = []
    valid_flags: list[bool] = []
    offset = HISTOGRAM_DIMENSION
    for cell in range(CELL_COUNT):
        observations = cell_magnitudes[cell_valid[:, cell], cell]
        count = int(observations.size)
        counts.append(count)
        ratios.append(count / pair_count if pair_count else 0.0)
        valid_flags.append(count > 0)
        if count:
            vector[offset + 2 * cell] = float(np.mean(observations))
            vector[offset + 2 * cell + 1] = float(np.std(observations, ddof=0))

    valid_motion_pairs = int(np.count_nonzero(pair_valid))
    quality = FeatureBQuality(
        frame_count=frame_count,
        pair_count=pair_count,
        valid_region_frames=valid_region_frames,
        valid_motion_pairs=valid_motion_pairs,
        region_frame_ratio=(valid_region_frames / frame_count if frame_count else 0.0),
        motion_pair_ratio=(valid_motion_pairs / pair_count if pair_count else 0.0),
        histogram_raw_mass=histogram_mass,
        histogram_valid=histogram_mass > EPSILON,
        cell_observation_counts=tuple(counts),
        cell_observation_ratios=tuple(ratios),
        cell_statistics_valid=tuple(valid_flags),
    )
    return FeatureBResult(vector=vector, quality=quality)


def _cell_indices(
    mask: np.ndarray,
    box: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Trả về tọa độ pixel tiền cảnh và chỉ số ô 6×2 tương ứng."""

    x, y, width, height = (int(value) for value in box)
    top = max(0, y)
    bottom = min(mask.shape[0], y + height)
    left = max(0, x)
    right = min(mask.shape[1], x + width)
    local_y, local_x = np.nonzero(mask[top:bottom, left:right])
    if local_y.size == 0:
        return (
            np.empty(0, dtype=np.int64),
            np.empty(0, dtype=np.int64),
            np.empty(0, dtype=np.int64),
        )
    image_y = local_y + top
    image_x = local_x + left
    rows = np.minimum(
        GRID_ROWS - 1,
        ((image_y - y) * GRID_ROWS // max(height, 1)).astype(np.int64),
    )
    columns = np.minimum(
        GRID_COLUMNS - 1,
        ((image_x - x) * GRID_COLUMNS // max(width, 1)).astype(np.int64),
    )
    cells = rows * GRID_COLUMNS + columns
    return image_y.astype(np.int64), image_x.astype(np.int64), cells


def extract_feature_b(
    video: GrayVideo,
    *,
    flow_config: FarnebackConfig | None = None,
) -> tuple[FeatureBResult, FeatureBDiagnostics]:
    """Trích xuất vector B từ video ảnh xám đã giải mã."""

    settings = flow_config or FarnebackConfig()
    frames = video.frames
    regions = estimate_person_regions(frames)
    pair_count = video.pair_count
    histogram_sums = np.zeros((CELL_COUNT, DIRECTION_BINS), dtype=np.float64)
    cell_magnitudes = np.zeros((pair_count, CELL_COUNT), dtype=np.float32)
    cell_valid = np.zeros((pair_count, CELL_COUNT), dtype=bool)
    cell_mean_vectors = np.zeros((pair_count, CELL_COUNT, 2), dtype=np.float32)
    pair_valid = np.zeros(pair_count, dtype=bool)

    for index, previous, current in video.frame_pairs():
        if not regions.valid[index]:
            continue
        flow = calculate_dense_flow(previous, current, settings)
        box = regions.boxes[index]
        body_flow = estimate_body_flow(
            flow,
            regions.masks[index],
            box,
            settings,
        )
        if body_flow is None:
            continue

        normalized_height = float(max(int(box[3]), 12))
        relative_flow = (flow - body_flow) / normalized_height
        image_y, image_x, cells = _cell_indices(regions.masks[index], box)
        if cells.size == 0:
            continue
        vectors = relative_flow[image_y, image_x]
        finite = np.isfinite(vectors).all(axis=1)
        if not np.any(finite):
            continue
        vectors = vectors[finite]
        cells = cells[finite]
        pair_valid[index] = True

        magnitude_means, observed_cells, vector_means = _accumulate_pair(
            histogram_sums,
            vectors,
            cells,
        )
        cell_magnitudes[index] = magnitude_means
        cell_mean_vectors[index] = vector_means
        cell_valid[index] = observed_cells

    result = summarize_feature_b(
        histogram_sums=histogram_sums,
        cell_magnitudes=cell_magnitudes,
        cell_valid=cell_valid,
        pair_valid=pair_valid,
        valid_region_frames=int(np.count_nonzero(regions.valid)),
        frame_count=video.frame_count,
    )
    diagnostics = FeatureBDiagnostics(
        regions=regions,
        pair_valid=pair_valid,
        cell_magnitudes=cell_magnitudes,
        cell_valid=cell_valid,
        cell_mean_vectors=cell_mean_vectors,
    )
    return result, diagnostics


def extract_feature_b_from_path(
    video_path: str | Path,
) -> tuple[FeatureBResult, FeatureBDiagnostics, GrayVideo]:
    """Đọc file rồi trích xuất B; tên/đường dẫn không tham gia phép đo."""

    video = load_gray_video(video_path)
    result, diagnostics = extract_feature_b(video)
    return result, diagnostics, video
