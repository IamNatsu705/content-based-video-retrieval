"""Trích xuất nhóm A: dịch chuyển toàn vùng người (16 chiều)."""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

import numpy as np

from cbvr.preprocessing.motion_flow import (
    FarnebackConfig,
    calculate_dense_flow,
    estimate_background_flow,
    estimate_body_flow,
)
from cbvr.preprocessing.person_region import PersonRegions, estimate_person_regions
from cbvr.preprocessing.video_reader import GrayVideo, load_gray_video


EPSILON: Final[float] = 1e-12
FEATURE_A_NAMES: Final[tuple[str, ...]] = (
    "body_motion_mean_x",
    "body_motion_mean_y",
    "body_motion_std_x",
    "body_motion_std_y",
    "body_motion_magnitude_q25",
    "body_motion_magnitude_q50",
    "body_motion_magnitude_q75",
    "body_motion_magnitude_mean_valid",
    "body_motion_magnitude_mean_all_pairs",
    "bbox_center_displacement_mean_x_all_pairs",
    "bbox_center_displacement_mean_y_all_pairs",
    "direction_consistency",
    "adjacent_vector_change_mean",
    "adjacent_vector_change_std",
    "bbox_aspect_ratio_mean",
    "bbox_aspect_ratio_std",
)


@dataclass(frozen=True, slots=True)
class FeatureAQuality:
    """Độ phủ phép đo; các trường này không thuộc vector A."""

    frame_count: int
    pair_count: int
    valid_region_frames: int
    valid_motion_pairs: int
    valid_center_pairs: int
    valid_adjacent_changes: int
    region_frame_ratio: float
    motion_pair_ratio: float
    center_pair_ratio: float
    motion_statistics_valid: bool
    center_statistics_valid: bool
    change_statistics_valid: bool
    bbox_statistics_valid: bool


@dataclass(frozen=True, slots=True)
class FeatureAResult:
    """Vector A cùng metadata chất lượng tách biệt."""

    vector: np.ndarray
    quality: FeatureAQuality

    def __post_init__(self) -> None:
        vector = np.asarray(self.vector)
        if vector.shape != (16,):
            raise ValueError("feature A vector must have shape (16,)")
        if not np.all(np.isfinite(vector)):
            raise ValueError("feature A vector must contain finite values")

    def named_values(self) -> dict[str, float]:
        return {
            name: float(value)
            for name, value in zip(FEATURE_A_NAMES, self.vector, strict=True)
        }

    def to_dict(self) -> dict[str, object]:
        return {
            "group": "A",
            "dimension": 16,
            "vector": [float(value) for value in self.vector],
            "named_values": self.named_values(),
            "quality": asdict(self.quality),
        }


@dataclass(frozen=True, slots=True)
class FeatureADiagnostics:
    """Quan sát trung gian phục vụ kiểm thử và trực quan hóa."""

    regions: PersonRegions
    a_vectors: np.ndarray
    motion_valid: np.ndarray
    center_displacements: np.ndarray
    center_valid: np.ndarray
    body_flows: np.ndarray
    background_flows: np.ndarray


def _safe_mean_std(values: np.ndarray) -> tuple[float, float]:
    if values.size == 0:
        return 0.0, 0.0
    return float(np.mean(values)), float(np.std(values, ddof=0))


def summarize_feature_a(
    *,
    a_vectors: np.ndarray,
    motion_valid: np.ndarray,
    center_displacements: np.ndarray,
    center_valid: np.ndarray,
    bbox_ratios: np.ndarray,
    bbox_valid: np.ndarray,
    valid_region_frames: int,
    frame_count: int,
) -> FeatureAResult:
    """Tổng hợp các quan sát A thành vector 16 chiều.

    Hàm thuần này là ranh giới kiểm thử cho công thức thống kê. Giá trị thiếu
    được điền 0, còn ý nghĩa thiếu dữ liệu nằm trong ``FeatureAQuality``.
    """

    pair_count = max(0, frame_count - 1)
    expected_pair_shape = (pair_count,)
    if a_vectors.shape != (pair_count, 2):
        raise ValueError("a_vectors must have shape (T-1,2)")
    if center_displacements.shape != (pair_count, 2):
        raise ValueError("center_displacements must have shape (T-1,2)")
    for name, values in (
        ("motion_valid", motion_valid),
        ("center_valid", center_valid),
        ("bbox_ratios", bbox_ratios),
        ("bbox_valid", bbox_valid),
    ):
        if values.shape != expected_pair_shape:
            raise ValueError(f"{name} must have shape (T-1,)")

    valid_vectors = a_vectors[motion_valid]
    vector = np.zeros(16, dtype=np.float32)
    if valid_vectors.size:
        vector[0:2] = np.mean(valid_vectors, axis=0)
        vector[2:4] = np.std(valid_vectors, axis=0, ddof=0)
        magnitudes = np.linalg.norm(valid_vectors, axis=1)
        vector[4:7] = np.quantile(
            magnitudes,
            [0.25, 0.5, 0.75],
            method="linear",
        )
        vector[7] = float(np.mean(magnitudes))
        if pair_count:
            vector[8] = float(np.sum(magnitudes) / pair_count)
        vector[11] = float(
            np.linalg.norm(np.sum(valid_vectors, axis=0))
            / max(float(np.sum(magnitudes)), EPSILON)
        )

    if pair_count and np.any(center_valid):
        vector[9:11] = np.sum(
            center_displacements[center_valid],
            axis=0,
        ) / pair_count

    adjacent_valid = (
        motion_valid[:-1] & motion_valid[1:]
        if pair_count >= 2
        else np.zeros(0, dtype=bool)
    )
    changes = (
        np.linalg.norm(np.diff(a_vectors, axis=0), axis=1)[adjacent_valid]
        if adjacent_valid.size
        else np.empty(0, dtype=np.float32)
    )
    vector[12], vector[13] = _safe_mean_std(changes)
    vector[14], vector[15] = _safe_mean_std(bbox_ratios[bbox_valid])

    valid_motion_pairs = int(np.count_nonzero(motion_valid))
    valid_center_pairs = int(np.count_nonzero(center_valid))
    valid_adjacent_changes = int(changes.size)
    quality = FeatureAQuality(
        frame_count=frame_count,
        pair_count=pair_count,
        valid_region_frames=valid_region_frames,
        valid_motion_pairs=valid_motion_pairs,
        valid_center_pairs=valid_center_pairs,
        valid_adjacent_changes=valid_adjacent_changes,
        region_frame_ratio=(valid_region_frames / frame_count if frame_count else 0.0),
        motion_pair_ratio=(valid_motion_pairs / pair_count if pair_count else 0.0),
        center_pair_ratio=(valid_center_pairs / pair_count if pair_count else 0.0),
        motion_statistics_valid=valid_motion_pairs > 0,
        center_statistics_valid=valid_center_pairs > 0,
        change_statistics_valid=valid_adjacent_changes > 0,
        bbox_statistics_valid=bool(np.any(bbox_valid)),
    )
    return FeatureAResult(vector=vector, quality=quality)


def _bbox_center(box: np.ndarray) -> np.ndarray:
    x, y, width, height = box.astype(np.float32)
    return np.array([x + width / 2.0, y + height / 2.0], dtype=np.float32)


def extract_feature_a(
    video: GrayVideo,
    *,
    flow_config: FarnebackConfig | None = None,
) -> tuple[FeatureAResult, FeatureADiagnostics]:
    """Trích xuất vector A từ video ảnh xám đã giải mã."""

    settings = flow_config or FarnebackConfig()
    frames = video.frames
    regions = estimate_person_regions(frames)
    pair_count = video.pair_count
    a_vectors = np.zeros((pair_count, 2), dtype=np.float32)
    body_flows = np.zeros((pair_count, 2), dtype=np.float32)
    background_flows = np.zeros((pair_count, 2), dtype=np.float32)
    motion_valid = np.zeros(pair_count, dtype=bool)
    center_displacements = np.zeros((pair_count, 2), dtype=np.float32)
    center_valid = np.zeros(pair_count, dtype=bool)
    bbox_ratios = np.zeros(pair_count, dtype=np.float32)
    bbox_valid = np.zeros(pair_count, dtype=bool)

    for index, previous, current in video.frame_pairs():
        flow = calculate_dense_flow(previous, current, settings)

        if regions.valid[index]:
            x, y, width, height = regions.boxes[index]
            normalized_height = float(max(int(height), 12))
            body_flow = estimate_body_flow(
                flow,
                regions.masks[index],
                regions.boxes[index],
                settings,
            )
            background_flow = estimate_background_flow(
                flow,
                regions.masks[index],
                settings,
            )

            if body_flow is not None and background_flow is not None:
                relative = (body_flow - background_flow) / normalized_height
                if np.all(np.isfinite(relative)):
                    body_flows[index] = body_flow
                    background_flows[index] = background_flow
                    a_vectors[index] = relative
                    motion_valid[index] = True
                    bbox_ratios[index] = float(width / max(int(height), 1))
                    bbox_valid[index] = True

        if regions.valid[index] and regions.valid[index + 1]:
            height = float(max(int(regions.boxes[index, 3]), 12))
            center_displacements[index] = (
                _bbox_center(regions.boxes[index + 1])
                - _bbox_center(regions.boxes[index])
            ) / height
            center_valid[index] = True

    result = summarize_feature_a(
        a_vectors=a_vectors,
        motion_valid=motion_valid,
        center_displacements=center_displacements,
        center_valid=center_valid,
        bbox_ratios=bbox_ratios,
        bbox_valid=bbox_valid,
        valid_region_frames=int(np.count_nonzero(regions.valid)),
        frame_count=video.frame_count,
    )
    diagnostics = FeatureADiagnostics(
        regions=regions,
        a_vectors=a_vectors,
        motion_valid=motion_valid,
        center_displacements=center_displacements,
        center_valid=center_valid,
        body_flows=body_flows,
        background_flows=background_flows,
    )
    return result, diagnostics


def extract_feature_a_from_path(
    video_path: str | Path,
) -> tuple[FeatureAResult, FeatureADiagnostics, GrayVideo]:
    """Đọc file rồi trích xuất A; tên/đường dẫn không tham gia phép đo."""

    video = load_gray_video(video_path)
    result, diagnostics = extract_feature_a(video)
    return result, diagnostics, video
