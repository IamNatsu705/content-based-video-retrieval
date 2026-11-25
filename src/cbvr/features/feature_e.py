"""Trích xuất nhóm E: hình dáng và phân bố mức xám vùng người (48 chiều)."""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

import cv2
import numpy as np

from cbvr.preprocessing.person_region import PersonRegions, estimate_person_regions
from cbvr.preprocessing.video_reader import GrayVideo, load_gray_video


NORMALIZED_SIZE: Final[int] = 32
PROJECTION_BANDS: Final[int] = 8
PROJECTION_BAND_HEIGHT: Final[int] = 4
GRAY_GRID_ROWS: Final[int] = 4
GRAY_GRID_COLUMNS: Final[int] = 2
HISTOGRAM_BINS: Final[int] = 16
FEATURE_E_DIMENSION: Final[int] = 48


FEATURE_E_NAMES: Final[tuple[str, ...]] = (
    tuple(
        f"band_{band}_horizontal_projection_{statistic}"
        for band in range(PROJECTION_BANDS)
        for statistic in ("mean", "std")
    )
    + tuple(
        f"cell_{row}_{column}_masked_gray_{statistic}"
        for row in range(GRAY_GRID_ROWS)
        for column in range(GRAY_GRID_COLUMNS)
        for statistic in ("mean", "std")
    )
    + tuple(f"gray_histogram_bin_{index}_mean" for index in range(HISTOGRAM_BINS))
)


@dataclass(frozen=True, slots=True)
class FeatureEQuality:
    """Độ phủ và cờ hợp lệ; các trường này không thuộc vector E."""

    frame_count: int
    valid_region_frames: int
    normalized_frame_count: int
    region_frame_ratio: float
    normalized_frame_ratio: float
    projection_observation_counts: tuple[int, ...]
    projection_observation_ratios: tuple[float, ...]
    projection_statistics_valid: tuple[bool, ...]
    gray_cell_observation_counts: tuple[int, ...]
    gray_cell_observation_ratios: tuple[float, ...]
    gray_cell_statistics_valid: tuple[bool, ...]
    histogram_observation_count: int
    histogram_observation_ratio: float
    histogram_statistics_valid: bool
    empty_normalized_masks: int
    mean_normalized_mask_area_ratio: float
    min_normalized_mask_area_ratio: float
    max_normalized_mask_area_ratio: float


@dataclass(frozen=True, slots=True)
class FeatureEResult:
    """Vector E cùng metadata chất lượng tách biệt."""

    vector: np.ndarray
    quality: FeatureEQuality

    def __post_init__(self) -> None:
        values = np.asarray(self.vector)
        if values.shape != (FEATURE_E_DIMENSION,):
            raise ValueError("feature E vector must have shape (48,)")
        if not np.all(np.isfinite(values)):
            raise ValueError("feature E vector must contain finite values")

    def named_values(self) -> dict[str, float]:
        return {
            name: float(value)
            for name, value in zip(FEATURE_E_NAMES, self.vector, strict=True)
        }

    def to_dict(self) -> dict[str, object]:
        return {
            "group": "E",
            "dimension": FEATURE_E_DIMENSION,
            "vector": [float(value) for value in self.vector],
            "named_values": self.named_values(),
            "quality": asdict(self.quality),
        }


@dataclass(frozen=True, slots=True)
class FeatureEDiagnostics:
    """Ảnh chuẩn hóa và phép đo từng frame phục vụ kiểm thử/trực quan hóa."""

    regions: PersonRegions
    normalized_images: np.ndarray
    normalized_masks: np.ndarray
    frame_valid: np.ndarray
    projection_values: np.ndarray
    gray_cell_values: np.ndarray
    histogram_values: np.ndarray
    normalized_mask_area_ratios: np.ndarray


def normalize_person_frame(
    frame: np.ndarray,
    mask: np.ndarray,
    box: np.ndarray | tuple[int, int, int, int],
) -> tuple[np.ndarray, np.ndarray, bool]:
    """Cắt hộp người rồi đưa ảnh/mask về 32×32 bằng nội suy phù hợp."""

    if frame.ndim != 2 or frame.dtype != np.uint8:
        raise ValueError("frame must be a uint8 grayscale image")
    if mask.shape != frame.shape:
        raise ValueError("mask must have the same shape as frame")

    x, y, width, height = (int(value) for value in box)
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(frame.shape[1], x + width)
    y1 = min(frame.shape[0], y + height)
    empty_image = np.zeros((NORMALIZED_SIZE, NORMALIZED_SIZE), dtype=np.uint8)
    empty_mask = np.zeros((NORMALIZED_SIZE, NORMALIZED_SIZE), dtype=bool)
    if width <= 0 or height <= 0 or x1 <= x0 or y1 <= y0:
        return empty_image, empty_mask, False

    cropped_image = frame[y0:y1, x0:x1]
    cropped_mask = np.asarray(mask[y0:y1, x0:x1], dtype=np.uint8)
    normalized_image = cv2.resize(
        cropped_image,
        (NORMALIZED_SIZE, NORMALIZED_SIZE),
        interpolation=cv2.INTER_LINEAR,
    )
    normalized_mask = cv2.resize(
        cropped_mask,
        (NORMALIZED_SIZE, NORMALIZED_SIZE),
        interpolation=cv2.INTER_NEAREST,
    ) > 0
    if not np.any(normalized_mask):
        return normalized_image, normalized_mask, False
    return normalized_image, normalized_mask, True


def measure_normalized_frame(
    normalized_image: np.ndarray,
    normalized_mask: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Đo 8 phép chiếu, 8 ô mức xám và histogram 16 bin của một frame."""

    expected = (NORMALIZED_SIZE, NORMALIZED_SIZE)
    if normalized_image.shape != expected or normalized_image.dtype != np.uint8:
        raise ValueError("normalized_image must be uint8 with shape (32,32)")
    if normalized_mask.shape != expected:
        raise ValueError("normalized_mask must have shape (32,32)")
    binary_mask = np.asarray(normalized_mask, dtype=bool)
    if not np.any(binary_mask):
        raise ValueError("normalized_mask must contain at least one person pixel")

    band_masks = binary_mask.reshape(
        PROJECTION_BANDS,
        PROJECTION_BAND_HEIGHT,
        NORMALIZED_SIZE,
    )
    projections = np.mean(np.any(band_masks, axis=1), axis=1, dtype=np.float64)

    masked_gray = normalized_image.astype(np.float64) / 255.0
    masked_gray *= binary_mask
    cell_values = masked_gray.reshape(
        GRAY_GRID_ROWS,
        NORMALIZED_SIZE // GRAY_GRID_ROWS,
        GRAY_GRID_COLUMNS,
        NORMALIZED_SIZE // GRAY_GRID_COLUMNS,
    ).mean(axis=(1, 3))

    bins = normalized_image[binary_mask].astype(np.int32) // 16
    histogram = np.bincount(bins, minlength=HISTOGRAM_BINS).astype(np.float64)
    histogram /= bins.size
    return (
        projections.astype(np.float32),
        cell_values.reshape(-1).astype(np.float32),
        histogram.astype(np.float32),
    )


def summarize_feature_e(
    *,
    projection_values: np.ndarray,
    gray_cell_values: np.ndarray,
    histogram_values: np.ndarray,
    frame_valid: np.ndarray,
    valid_region_frames: int,
    normalized_mask_area_ratios: np.ndarray,
) -> FeatureEResult:
    """Tổng hợp phép đo từng frame thành 16 + 16 + 16 chiều của E."""

    frame_count = int(frame_valid.size)
    if projection_values.shape != (frame_count, PROJECTION_BANDS):
        raise ValueError("projection_values must have shape (T,8)")
    if gray_cell_values.shape != (frame_count, GRAY_GRID_ROWS * GRAY_GRID_COLUMNS):
        raise ValueError("gray_cell_values must have shape (T,8)")
    if histogram_values.shape != (frame_count, HISTOGRAM_BINS):
        raise ValueError("histogram_values must have shape (T,16)")
    if normalized_mask_area_ratios.shape != (frame_count,):
        raise ValueError("normalized_mask_area_ratios must have shape (T,)")

    flags = np.asarray(frame_valid, dtype=bool)
    count = int(np.count_nonzero(flags))
    vector = np.zeros(FEATURE_E_DIMENSION, dtype=np.float32)
    if count:
        projection_mean = np.mean(projection_values[flags], axis=0)
        projection_std = np.std(projection_values[flags], axis=0, ddof=0)
        vector[:16] = np.column_stack((projection_mean, projection_std)).reshape(-1)

        gray_mean = np.mean(gray_cell_values[flags], axis=0)
        gray_std = np.std(gray_cell_values[flags], axis=0, ddof=0)
        vector[16:32] = np.column_stack((gray_mean, gray_std)).reshape(-1)
        vector[32:] = np.mean(histogram_values[flags], axis=0)

    ratio = count / frame_count if frame_count else 0.0
    valid_areas = normalized_mask_area_ratios[flags]
    quality = FeatureEQuality(
        frame_count=frame_count,
        valid_region_frames=valid_region_frames,
        normalized_frame_count=count,
        region_frame_ratio=(valid_region_frames / frame_count if frame_count else 0.0),
        normalized_frame_ratio=ratio,
        projection_observation_counts=(count,) * PROJECTION_BANDS,
        projection_observation_ratios=(ratio,) * PROJECTION_BANDS,
        projection_statistics_valid=(count > 0,) * PROJECTION_BANDS,
        gray_cell_observation_counts=(count,) * (GRAY_GRID_ROWS * GRAY_GRID_COLUMNS),
        gray_cell_observation_ratios=(ratio,) * (GRAY_GRID_ROWS * GRAY_GRID_COLUMNS),
        gray_cell_statistics_valid=(count > 0,) * (GRAY_GRID_ROWS * GRAY_GRID_COLUMNS),
        histogram_observation_count=count,
        histogram_observation_ratio=ratio,
        histogram_statistics_valid=count > 0,
        empty_normalized_masks=max(0, valid_region_frames - count),
        mean_normalized_mask_area_ratio=(float(np.mean(valid_areas)) if count else 0.0),
        min_normalized_mask_area_ratio=(float(np.min(valid_areas)) if count else 0.0),
        max_normalized_mask_area_ratio=(float(np.max(valid_areas)) if count else 0.0),
    )
    return FeatureEResult(vector=vector, quality=quality)


def extract_feature_e(video: GrayVideo) -> tuple[FeatureEResult, FeatureEDiagnostics]:
    """Trích xuất E chỉ từ chuỗi frame ảnh xám đã giải mã của video."""

    regions = estimate_person_regions(video.frames)
    frame_count = video.frame_count
    normalized_images = np.zeros(
        (frame_count, NORMALIZED_SIZE, NORMALIZED_SIZE), dtype=np.uint8
    )
    normalized_masks = np.zeros_like(normalized_images, dtype=bool)
    frame_valid = np.zeros(frame_count, dtype=bool)
    projections = np.zeros((frame_count, PROJECTION_BANDS), dtype=np.float32)
    gray_cells = np.zeros(
        (frame_count, GRAY_GRID_ROWS * GRAY_GRID_COLUMNS), dtype=np.float32
    )
    histograms = np.zeros((frame_count, HISTOGRAM_BINS), dtype=np.float32)
    mask_area_ratios = np.zeros(frame_count, dtype=np.float32)

    for index in np.flatnonzero(regions.valid):
        image, mask, valid = normalize_person_frame(
            video.frames[index],
            regions.masks[index],
            regions.boxes[index],
        )
        normalized_images[index] = image
        normalized_masks[index] = mask
        if not valid:
            continue
        frame_valid[index] = True
        mask_area_ratios[index] = np.mean(mask)
        projections[index], gray_cells[index], histograms[index] = (
            measure_normalized_frame(image, mask)
        )

    result = summarize_feature_e(
        projection_values=projections,
        gray_cell_values=gray_cells,
        histogram_values=histograms,
        frame_valid=frame_valid,
        valid_region_frames=int(np.count_nonzero(regions.valid)),
        normalized_mask_area_ratios=mask_area_ratios,
    )
    diagnostics = FeatureEDiagnostics(
        regions=regions,
        normalized_images=normalized_images,
        normalized_masks=normalized_masks,
        frame_valid=frame_valid,
        projection_values=projections,
        gray_cell_values=gray_cells,
        histogram_values=histograms,
        normalized_mask_area_ratios=mask_area_ratios,
    )
    return result, diagnostics


def extract_feature_e_from_path(
    video_path: str | Path,
) -> tuple[FeatureEResult, FeatureEDiagnostics, GrayVideo]:
    """Đọc file rồi trích E; tên/đường dẫn không tham gia phép đo."""

    video = load_gray_video(video_path)
    result, diagnostics = extract_feature_e(video)
    return result, diagnostics, video
