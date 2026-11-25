"""Trích xuất nhóm C: phối hợp chuyển động hai phía (24 chiều)."""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

import cv2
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
FEATURE_C_DIMENSION: Final[int] = GRID_ROWS * 4
SUPPORT_DILATION_SIZE: Final[int] = 7
EPSILON: Final[float] = 1e-12
CORRELATION_STD_EPSILON: Final[float] = 1e-8


FEATURE_C_NAMES: Final[tuple[str, ...]] = tuple(
    f"row_{row}_{statistic}"
    for row in range(GRID_ROWS)
    for statistic in (
        "bilateral_balance_mean",
        "left_right_correlation",
        "inward_motion_mean",
        "outward_motion_mean",
    )
)


@dataclass(frozen=True, slots=True)
class FeatureCQuality:
    """Độ phủ và tính xác định; các trường này không thuộc vector C."""

    frame_count: int
    pair_count: int
    valid_region_frames: int
    valid_motion_pairs: int
    region_frame_ratio: float
    motion_pair_ratio: float
    row_observation_counts: tuple[int, ...]
    row_observation_ratios: tuple[float, ...]
    row_statistics_valid: tuple[bool, ...]
    correlation_valid: tuple[bool, ...]
    left_activity_std: tuple[float, ...]
    right_activity_std: tuple[float, ...]
    support_area_ratio_mean: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class FeatureCResult:
    """Vector C cùng metadata chất lượng tách biệt."""

    vector: np.ndarray
    quality: FeatureCQuality

    def __post_init__(self) -> None:
        values = np.asarray(self.vector)
        if values.shape != (FEATURE_C_DIMENSION,):
            raise ValueError("feature C vector must have shape (24,)")
        if not np.all(np.isfinite(values)):
            raise ValueError("feature C vector must contain finite values")

    def named_values(self) -> dict[str, float]:
        return {
            name: float(value)
            for name, value in zip(FEATURE_C_NAMES, self.vector, strict=True)
        }

    def to_dict(self) -> dict[str, object]:
        return {
            "group": "C",
            "dimension": FEATURE_C_DIMENSION,
            "vector": [float(value) for value in self.vector],
            "named_values": self.named_values(),
            "quality": asdict(self.quality),
        }


@dataclass(frozen=True, slots=True)
class FeatureCDiagnostics:
    """Quan sát trung gian phục vụ kiểm thử và trực quan hóa."""

    regions: PersonRegions
    support_masks: np.ndarray
    pair_valid: np.ndarray
    row_valid: np.ndarray
    left_activity: np.ndarray
    right_activity: np.ndarray
    inward_motion: np.ndarray
    outward_motion: np.ndarray
    half_mean_vectors: np.ndarray


def support_mask_within_box(mask: np.ndarray, box: np.ndarray) -> np.ndarray:
    """Nở mặt nạ tối đa ba pixel mỗi phía nhưng không vượt khỏi hộp."""

    if mask.ndim != 2 or mask.dtype != np.bool_:
        raise ValueError("mask must be a 2D boolean array")
    x, y, width, height = (int(value) for value in box)
    support = cv2.dilate(
        mask.astype(np.uint8),
        np.ones((SUPPORT_DILATION_SIZE, SUPPORT_DILATION_SIZE), dtype=np.uint8),
        iterations=1,
    ).astype(bool)
    inside_box = np.zeros_like(mask, dtype=bool)
    top = max(0, y)
    bottom = min(mask.shape[0], y + height)
    left = max(0, x)
    right = min(mask.shape[1], x + width)
    if top < bottom and left < right:
        inside_box[top:bottom, left:right] = True
    return support & inside_box


def bilateral_row_measurements(
    relative_flow: np.ndarray,
    support_mask: np.ndarray,
    box: np.ndarray,
) -> tuple[
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
]:
    """Tính L, R, I, O và chẩn đoán cho sáu hàng của một cặp frame."""

    if relative_flow.ndim != 3 or relative_flow.shape[2] != 2:
        raise ValueError("relative_flow must have shape (H,W,2)")
    if support_mask.shape != relative_flow.shape[:2]:
        raise ValueError("support_mask must match the flow image")

    x, y, width, height = (int(value) for value in box)
    top = max(0, y)
    bottom = min(relative_flow.shape[0], y + height)
    left = max(0, x)
    right = min(relative_flow.shape[1], x + width)
    left_activity = np.zeros(GRID_ROWS, dtype=np.float64)
    right_activity = np.zeros(GRID_ROWS, dtype=np.float64)
    inward = np.zeros(GRID_ROWS, dtype=np.float64)
    outward = np.zeros(GRID_ROWS, dtype=np.float64)
    row_valid = np.zeros(GRID_ROWS, dtype=bool)
    support_area_ratio = np.zeros(GRID_ROWS, dtype=np.float64)
    half_mean_vectors = np.zeros((GRID_ROWS, GRID_COLUMNS, 2), dtype=np.float32)
    if top >= bottom or left >= right:
        return (
            left_activity,
            right_activity,
            inward,
            outward,
            row_valid,
            support_area_ratio,
            half_mean_vectors,
        )

    image_y, image_x = np.mgrid[top:bottom, left:right]
    rows = np.minimum(
        GRID_ROWS - 1,
        ((image_y - y) * GRID_ROWS // max(height, 1)).astype(np.int64),
    )
    columns = np.minimum(
        GRID_COLUMNS - 1,
        ((image_x - x) * GRID_COLUMNS // max(width, 1)).astype(np.int64),
    )
    slots = rows * GRID_COLUMNS + columns
    half_areas = np.bincount(slots.reshape(-1), minlength=GRID_ROWS * GRID_COLUMNS)
    if np.any(half_areas == 0):
        return (
            left_activity,
            right_activity,
            inward,
            outward,
            row_valid,
            support_area_ratio,
            half_mean_vectors,
        )

    local_support = support_mask[top:bottom, left:right]
    support_y, support_x = np.nonzero(local_support)
    support_slots = slots[support_y, support_x]
    vectors = relative_flow[top:bottom, left:right][support_y, support_x]
    finite = np.isfinite(vectors).all(axis=1)
    vectors = vectors[finite]
    support_slots = support_slots[finite]

    magnitudes = np.linalg.norm(vectors, axis=1)
    x_flow = vectors[:, 0]
    magnitude_sums = np.bincount(
        support_slots,
        weights=magnitudes,
        minlength=GRID_ROWS * GRID_COLUMNS,
    )
    positive_x_sums = np.bincount(
        support_slots,
        weights=np.maximum(x_flow, 0.0),
        minlength=GRID_ROWS * GRID_COLUMNS,
    )
    negative_x_sums = np.bincount(
        support_slots,
        weights=np.maximum(-x_flow, 0.0),
        minlength=GRID_ROWS * GRID_COLUMNS,
    )
    support_counts = np.bincount(
        support_slots,
        minlength=GRID_ROWS * GRID_COLUMNS,
    )
    normalized_magnitude = magnitude_sums / half_areas
    normalized_positive_x = positive_x_sums / half_areas
    normalized_negative_x = negative_x_sums / half_areas

    left_activity[:] = normalized_magnitude[0::2]
    right_activity[:] = normalized_magnitude[1::2]
    left_positive = normalized_positive_x[0::2]
    left_negative = normalized_negative_x[0::2]
    right_positive = normalized_positive_x[1::2]
    right_negative = normalized_negative_x[1::2]
    horizontal_total = left_positive + left_negative + right_positive + right_negative
    inward[:] = 2.0 * np.minimum(left_positive, right_negative) / np.maximum(
        horizontal_total,
        EPSILON,
    )
    outward[:] = 2.0 * np.minimum(left_negative, right_positive) / np.maximum(
        horizontal_total,
        EPSILON,
    )
    row_valid[:] = True
    row_areas = half_areas[0::2] + half_areas[1::2]
    support_area_ratio[:] = (
        support_counts[0::2] + support_counts[1::2]
    ) / row_areas

    if vectors.size:
        x_sums = np.bincount(
            support_slots,
            weights=vectors[:, 0],
            minlength=GRID_ROWS * GRID_COLUMNS,
        )
        y_sums = np.bincount(
            support_slots,
            weights=vectors[:, 1],
            minlength=GRID_ROWS * GRID_COLUMNS,
        )
        observed = support_counts > 0
        flat_means = half_mean_vectors.reshape(-1, 2)
        flat_means[observed, 0] = x_sums[observed] / support_counts[observed]
        flat_means[observed, 1] = y_sums[observed] / support_counts[observed]

    return (
        left_activity,
        right_activity,
        inward,
        outward,
        row_valid,
        support_area_ratio,
        half_mean_vectors,
    )


def summarize_feature_c(
    *,
    left_activity: np.ndarray,
    right_activity: np.ndarray,
    inward_motion: np.ndarray,
    outward_motion: np.ndarray,
    row_valid: np.ndarray,
    pair_valid: np.ndarray,
    support_area_ratio: np.ndarray,
    valid_region_frames: int,
    frame_count: int,
) -> FeatureCResult:
    """Tổng hợp chuỗi sáu hàng thành vector C 24 chiều."""

    pair_count = max(0, frame_count - 1)
    expected = (pair_count, GRID_ROWS)
    for name, values in (
        ("left_activity", left_activity),
        ("right_activity", right_activity),
        ("inward_motion", inward_motion),
        ("outward_motion", outward_motion),
        ("row_valid", row_valid),
        ("support_area_ratio", support_area_ratio),
    ):
        if values.shape != expected:
            raise ValueError(f"{name} must have shape (T-1,6)")
    if pair_valid.shape != (pair_count,):
        raise ValueError("pair_valid must have shape (T-1,)")

    vector = np.zeros(FEATURE_C_DIMENSION, dtype=np.float32)
    counts: list[int] = []
    ratios: list[float] = []
    row_flags: list[bool] = []
    correlation_flags: list[bool] = []
    left_stds: list[float] = []
    right_stds: list[float] = []
    support_means: list[float] = []

    for row in range(GRID_ROWS):
        valid = row_valid[:, row]
        left = left_activity[valid, row].astype(np.float64)
        right = right_activity[valid, row].astype(np.float64)
        inward = inward_motion[valid, row].astype(np.float64)
        outward = outward_motion[valid, row].astype(np.float64)
        support = support_area_ratio[valid, row].astype(np.float64)
        count = int(left.size)
        counts.append(count)
        ratios.append(count / pair_count if pair_count else 0.0)
        row_flags.append(count > 0)
        offset = row * 4
        if not count:
            correlation_flags.append(False)
            left_stds.append(0.0)
            right_stds.append(0.0)
            support_means.append(0.0)
            continue

        balance = np.minimum(left, right) / np.maximum(
            np.maximum(left, right),
            EPSILON,
        )
        vector[offset] = float(np.mean(balance))
        vector[offset + 2] = float(np.mean(inward))
        vector[offset + 3] = float(np.mean(outward))
        left_std = float(np.std(left, ddof=0))
        right_std = float(np.std(right, ddof=0))
        left_stds.append(left_std)
        right_stds.append(right_std)
        support_means.append(float(np.mean(support)))
        correlation_valid = (
            count >= 2
            and left_std >= CORRELATION_STD_EPSILON
            and right_std >= CORRELATION_STD_EPSILON
        )
        correlation_flags.append(correlation_valid)
        if correlation_valid:
            centered_left = left - np.mean(left)
            centered_right = right - np.mean(right)
            correlation = float(
                np.mean(centered_left * centered_right) / (left_std * right_std)
            )
            vector[offset + 1] = float(np.clip(correlation, -1.0, 1.0))

    quality = FeatureCQuality(
        frame_count=frame_count,
        pair_count=pair_count,
        valid_region_frames=valid_region_frames,
        valid_motion_pairs=int(np.count_nonzero(pair_valid)),
        region_frame_ratio=(valid_region_frames / frame_count if frame_count else 0.0),
        motion_pair_ratio=(
            int(np.count_nonzero(pair_valid)) / pair_count if pair_count else 0.0
        ),
        row_observation_counts=tuple(counts),
        row_observation_ratios=tuple(ratios),
        row_statistics_valid=tuple(row_flags),
        correlation_valid=tuple(correlation_flags),
        left_activity_std=tuple(left_stds),
        right_activity_std=tuple(right_stds),
        support_area_ratio_mean=tuple(support_means),
    )
    return FeatureCResult(vector=vector, quality=quality)


def extract_feature_c(
    video: GrayVideo,
    *,
    flow_config: FarnebackConfig | None = None,
) -> tuple[FeatureCResult, FeatureCDiagnostics]:
    """Trích xuất vector C từ video ảnh xám đã giải mã."""

    settings = flow_config or FarnebackConfig()
    frames = video.frames
    regions = estimate_person_regions(frames)
    pair_count = video.pair_count
    support_masks = np.zeros_like(regions.masks, dtype=bool)
    left_activity = np.zeros((pair_count, GRID_ROWS), dtype=np.float32)
    right_activity = np.zeros((pair_count, GRID_ROWS), dtype=np.float32)
    inward_motion = np.zeros((pair_count, GRID_ROWS), dtype=np.float32)
    outward_motion = np.zeros((pair_count, GRID_ROWS), dtype=np.float32)
    support_area_ratio = np.zeros((pair_count, GRID_ROWS), dtype=np.float32)
    half_mean_vectors = np.zeros(
        (pair_count, GRID_ROWS, GRID_COLUMNS, 2),
        dtype=np.float32,
    )
    row_valid = np.zeros((pair_count, GRID_ROWS), dtype=bool)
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
        support = support_mask_within_box(regions.masks[index], box)
        support_masks[index] = support
        (
            left,
            right,
            inward,
            outward,
            valid_rows,
            support_ratio,
            mean_vectors,
        ) = bilateral_row_measurements(relative_flow, support, box)
        if not np.all(valid_rows):
            continue

        left_activity[index] = left
        right_activity[index] = right
        inward_motion[index] = inward
        outward_motion[index] = outward
        support_area_ratio[index] = support_ratio
        half_mean_vectors[index] = mean_vectors
        row_valid[index] = valid_rows
        pair_valid[index] = True

    result = summarize_feature_c(
        left_activity=left_activity,
        right_activity=right_activity,
        inward_motion=inward_motion,
        outward_motion=outward_motion,
        row_valid=row_valid,
        pair_valid=pair_valid,
        support_area_ratio=support_area_ratio,
        valid_region_frames=int(np.count_nonzero(regions.valid)),
        frame_count=video.frame_count,
    )
    diagnostics = FeatureCDiagnostics(
        regions=regions,
        support_masks=support_masks,
        pair_valid=pair_valid,
        row_valid=row_valid,
        left_activity=left_activity,
        right_activity=right_activity,
        inward_motion=inward_motion,
        outward_motion=outward_motion,
        half_mean_vectors=half_mean_vectors,
    )
    return result, diagnostics


def extract_feature_c_from_path(
    video_path: str | Path,
) -> tuple[FeatureCResult, FeatureCDiagnostics, GrayVideo]:
    """Đọc file rồi trích xuất C; tên/đường dẫn không tham gia phép đo."""

    video = load_gray_video(video_path)
    result, diagnostics = extract_feature_c(video)
    return result, diagnostics, video
