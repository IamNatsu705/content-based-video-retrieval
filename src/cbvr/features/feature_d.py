"""Trích xuất nhóm D: tính lặp và diễn biến thời gian (84 chiều)."""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

import numpy as np

from cbvr.features.feature_b import FeatureBDiagnostics, extract_feature_b
from cbvr.preprocessing.person_region import PersonRegions
from cbvr.preprocessing.video_reader import GrayVideo, load_gray_video


GRID_ROWS: Final[int] = 6
FIXED_LAGS: Final[tuple[int, ...]] = (3, 5, 8, 12, 16, 24, 32, 48)
SEGMENT_COUNT: Final[int] = 4
MAX_PEAK_LAG: Final[int] = 48
MIN_CORRELATION_LENGTH: Final[int] = 25
DETREND_STD_THRESHOLD: Final[float] = 1e-4
CORRELATION_EPSILON: Final[float] = 1e-12
FEATURE_D_DIMENSION: Final[int] = 84


FEATURE_D_NAMES: Final[tuple[str, ...]] = (
    tuple(
        f"row_{row}_lag_{lag}_correlation"
        for row in range(GRID_ROWS)
        for lag in FIXED_LAGS
    )
    + tuple(
        f"row_{row}_peak_{statistic}"
        for row in range(GRID_ROWS)
        for statistic in ("lag_normalized", "correlation")
    )
    + tuple(
        f"segment_{segment}_row_{row}_activity_mean"
        for segment in range(SEGMENT_COUNT)
        for row in range(GRID_ROWS)
    )
)


@dataclass(frozen=True, slots=True)
class FeatureDQuality:
    """Độ phủ và cờ hợp lệ; các trường này không thuộc vector D."""

    frame_count: int
    pair_count: int
    valid_region_frames: int
    valid_motion_pairs: int
    region_frame_ratio: float
    motion_pair_ratio: float
    row_observation_counts: tuple[int, ...]
    row_observation_ratios: tuple[float, ...]
    longest_segment_start: tuple[int, ...]
    longest_segment_length: tuple[int, ...]
    detrended_std: tuple[float, ...]
    fixed_lag_valid: tuple[tuple[bool, ...], ...]
    fixed_lag_overlap_counts: tuple[tuple[int, ...], ...]
    peak_valid: tuple[bool, ...]
    peak_lag_frames: tuple[int, ...]
    segment_observation_counts: tuple[tuple[int, ...], ...]
    segment_observation_ratios: tuple[tuple[float, ...], ...]
    segment_statistics_valid: tuple[tuple[bool, ...], ...]


@dataclass(frozen=True, slots=True)
class FeatureDResult:
    """Vector D cùng metadata chất lượng tách biệt."""

    vector: np.ndarray
    quality: FeatureDQuality

    def __post_init__(self) -> None:
        values = np.asarray(self.vector)
        if values.shape != (FEATURE_D_DIMENSION,):
            raise ValueError("feature D vector must have shape (84,)")
        if not np.all(np.isfinite(values)):
            raise ValueError("feature D vector must contain finite values")

    def named_values(self) -> dict[str, float]:
        return {
            name: float(value)
            for name, value in zip(FEATURE_D_NAMES, self.vector, strict=True)
        }

    def to_dict(self) -> dict[str, object]:
        return {
            "group": "D",
            "dimension": FEATURE_D_DIMENSION,
            "vector": [float(value) for value in self.vector],
            "named_values": self.named_values(),
            "quality": asdict(self.quality),
        }


@dataclass(frozen=True, slots=True)
class FeatureDDiagnostics:
    """Chuỗi và kết quả trung gian phục vụ kiểm thử/trực quan hóa."""

    regions: PersonRegions
    pair_valid: np.ndarray
    row_activity: np.ndarray
    row_valid: np.ndarray
    detrended_activity: np.ndarray
    longest_segment_start: np.ndarray
    longest_segment_stop: np.ndarray
    fixed_lag_correlations: np.ndarray
    fixed_lag_valid: np.ndarray
    peak_lag_frames: np.ndarray
    peak_correlations: np.ndarray
    peak_valid: np.ndarray


def longest_contiguous_valid_segment(valid: np.ndarray) -> tuple[int, int]:
    """Trả đoạn ``[start, stop)`` True dài nhất; hòa thì chọn đoạn sớm hơn."""

    flags = np.asarray(valid, dtype=bool)
    if flags.ndim != 1:
        raise ValueError("valid must be one-dimensional")
    best_start = 0
    best_stop = 0
    current_start: int | None = None
    for index, flag in enumerate(flags):
        if flag and current_start is None:
            current_start = index
        if not flag and current_start is not None:
            if index - current_start > best_stop - best_start:
                best_start, best_stop = current_start, index
            current_start = None
    if current_start is not None and flags.size - current_start > best_stop - best_start:
        best_start, best_stop = current_start, int(flags.size)
    return best_start, best_stop


def linear_detrend(values: np.ndarray) -> np.ndarray:
    """Loại thành phần tuyến tính bình phương tối thiểu khỏi chuỗi 1D."""

    signal = np.asarray(values, dtype=np.float64)
    if signal.ndim != 1:
        raise ValueError("values must be one-dimensional")
    if signal.size == 0:
        return signal.copy()
    positions = np.arange(signal.size, dtype=np.float64)
    design = np.column_stack((positions, np.ones(signal.size, dtype=np.float64)))
    coefficients, *_ = np.linalg.lstsq(design, signal, rcond=None)
    return signal - design @ coefficients


def lagged_correlation(
    detrended: np.ndarray,
    lag: int,
) -> tuple[float, bool, int]:
    """Tính tương quan chồng lấp tại một lag theo điều kiện của đặc tả D."""

    signal = np.asarray(detrended, dtype=np.float64)
    if signal.ndim != 1:
        raise ValueError("detrended must be one-dimensional")
    if lag <= 0:
        raise ValueError("lag must be positive")
    length = int(signal.size)
    overlap = max(0, length - lag)
    if length < max(MIN_CORRELATION_LENGTH, 2 * lag):
        return 0.0, False, overlap
    if float(np.std(signal, ddof=0)) < DETREND_STD_THRESHOLD:
        return 0.0, False, overlap

    first = signal[:-lag]
    second = signal[lag:]
    first_std = float(np.std(first, ddof=0))
    second_std = float(np.std(second, ddof=0))
    denominator = first_std * second_std
    if denominator <= CORRELATION_EPSILON:
        return 0.0, False, overlap
    correlation = float(
        np.mean((first - np.mean(first)) * (second - np.mean(second)))
        / denominator
    )
    return float(np.clip(correlation, -1.0, 1.0)), True, overlap


def row_activity_from_feature_b(
    diagnostics: FeatureBDiagnostics,
) -> tuple[np.ndarray, np.ndarray]:
    """Lấy trung bình hai ô cường độ B cho từng hàng và giữ cờ hợp lệ."""

    pair_count = diagnostics.cell_magnitudes.shape[0]
    magnitudes = diagnostics.cell_magnitudes.reshape(pair_count, GRID_ROWS, 2)
    cell_valid = diagnostics.cell_valid.reshape(pair_count, GRID_ROWS, 2)
    row_valid = np.all(cell_valid, axis=2) & diagnostics.pair_valid[:, None]
    row_activity = np.zeros((pair_count, GRID_ROWS), dtype=np.float32)
    means = np.mean(magnitudes, axis=2)
    row_activity[row_valid] = means[row_valid]
    return row_activity, row_valid


def summarize_feature_d(
    *,
    row_activity: np.ndarray,
    row_valid: np.ndarray,
    pair_valid: np.ndarray,
    valid_region_frames: int,
    frame_count: int,
) -> tuple[FeatureDResult, dict[str, np.ndarray]]:
    """Tổng hợp chuỗi hoạt động thành 48 lag + 12 đỉnh + 24 đoạn."""

    pair_count = max(0, frame_count - 1)
    expected = (pair_count, GRID_ROWS)
    if row_activity.shape != expected:
        raise ValueError("row_activity must have shape (T-1,6)")
    if row_valid.shape != expected:
        raise ValueError("row_valid must have shape (T-1,6)")
    if pair_valid.shape != (pair_count,):
        raise ValueError("pair_valid must have shape (T-1,)")

    vector = np.zeros(FEATURE_D_DIMENSION, dtype=np.float32)
    fixed_correlations = np.zeros((GRID_ROWS, len(FIXED_LAGS)), dtype=np.float32)
    fixed_valid = np.zeros((GRID_ROWS, len(FIXED_LAGS)), dtype=bool)
    fixed_overlaps = np.zeros((GRID_ROWS, len(FIXED_LAGS)), dtype=np.int32)
    peak_lags = np.zeros(GRID_ROWS, dtype=np.int32)
    peak_correlations = np.zeros(GRID_ROWS, dtype=np.float32)
    peak_valid = np.zeros(GRID_ROWS, dtype=bool)
    longest_starts = np.zeros(GRID_ROWS, dtype=np.int32)
    longest_stops = np.zeros(GRID_ROWS, dtype=np.int32)
    detrended_full = np.full((pair_count, GRID_ROWS), np.nan, dtype=np.float32)
    detrended_stds = np.zeros(GRID_ROWS, dtype=np.float64)
    row_counts = np.count_nonzero(row_valid, axis=0).astype(np.int32)

    for row in range(GRID_ROWS):
        start, stop = longest_contiguous_valid_segment(row_valid[:, row])
        longest_starts[row] = start
        longest_stops[row] = stop
        signal = row_activity[start:stop, row].astype(np.float64)
        detrended = linear_detrend(signal)
        if detrended.size:
            detrended_full[start:stop, row] = detrended.astype(np.float32)
            detrended_stds[row] = float(np.std(detrended, ddof=0))

        for lag_index, lag in enumerate(FIXED_LAGS):
            correlation, valid, overlap = lagged_correlation(detrended, lag)
            fixed_correlations[row, lag_index] = correlation
            fixed_valid[row, lag_index] = valid
            fixed_overlaps[row, lag_index] = overlap
            vector[row * len(FIXED_LAGS) + lag_index] = correlation

        maximum_lag = min(MAX_PEAK_LAG, int(detrended.size // 2))
        all_correlations: dict[int, float] = {}
        all_valid: dict[int, bool] = {}
        for lag in range(3, maximum_lag + 1):
            correlation, valid, _ = lagged_correlation(detrended, lag)
            all_correlations[lag] = correlation
            all_valid[lag] = valid
        candidates: list[tuple[float, int]] = []
        for lag in range(4, maximum_lag):
            if not (
                all_valid.get(lag - 1, False)
                and all_valid.get(lag, False)
                and all_valid.get(lag + 1, False)
            ):
                continue
            center = all_correlations[lag]
            if (
                center > 0.0
                and center > all_correlations[lag - 1]
                and center > all_correlations[lag + 1]
            ):
                candidates.append((center, lag))
        if candidates:
            strength, lag = max(candidates, key=lambda item: (item[0], -item[1]))
            peak_lags[row] = lag
            peak_correlations[row] = strength
            peak_valid[row] = True
            peak_offset = 48 + row * 2
            vector[peak_offset] = lag / MAX_PEAK_LAG
            vector[peak_offset + 1] = strength

    segment_counts = np.zeros((SEGMENT_COUNT, GRID_ROWS), dtype=np.int32)
    segment_ratios = np.zeros((SEGMENT_COUNT, GRID_ROWS), dtype=np.float64)
    segment_valid = np.zeros((SEGMENT_COUNT, GRID_ROWS), dtype=bool)
    for segment, indices in enumerate(np.array_split(np.arange(pair_count), SEGMENT_COUNT)):
        segment_size = int(indices.size)
        for row in range(GRID_ROWS):
            valid = row_valid[indices, row]
            count = int(np.count_nonzero(valid))
            segment_counts[segment, row] = count
            segment_ratios[segment, row] = count / segment_size if segment_size else 0.0
            segment_valid[segment, row] = count > 0
            if count:
                offset = 60 + segment * GRID_ROWS + row
                vector[offset] = float(np.mean(row_activity[indices[valid], row]))

    quality = FeatureDQuality(
        frame_count=frame_count,
        pair_count=pair_count,
        valid_region_frames=valid_region_frames,
        valid_motion_pairs=int(np.count_nonzero(pair_valid)),
        region_frame_ratio=(valid_region_frames / frame_count if frame_count else 0.0),
        motion_pair_ratio=(
            int(np.count_nonzero(pair_valid)) / pair_count if pair_count else 0.0
        ),
        row_observation_counts=tuple(int(value) for value in row_counts),
        row_observation_ratios=tuple(
            float(value / pair_count) if pair_count else 0.0 for value in row_counts
        ),
        longest_segment_start=tuple(int(value) for value in longest_starts),
        longest_segment_length=tuple(
            int(stop - start) for start, stop in zip(longest_starts, longest_stops, strict=True)
        ),
        detrended_std=tuple(float(value) for value in detrended_stds),
        fixed_lag_valid=tuple(tuple(bool(value) for value in row) for row in fixed_valid),
        fixed_lag_overlap_counts=tuple(
            tuple(int(value) for value in row) for row in fixed_overlaps
        ),
        peak_valid=tuple(bool(value) for value in peak_valid),
        peak_lag_frames=tuple(int(value) for value in peak_lags),
        segment_observation_counts=tuple(
            tuple(int(value) for value in row) for row in segment_counts
        ),
        segment_observation_ratios=tuple(
            tuple(float(value) for value in row) for row in segment_ratios
        ),
        segment_statistics_valid=tuple(
            tuple(bool(value) for value in row) for row in segment_valid
        ),
    )
    diagnostics = {
        "detrended_activity": detrended_full,
        "longest_segment_start": longest_starts,
        "longest_segment_stop": longest_stops,
        "fixed_lag_correlations": fixed_correlations,
        "fixed_lag_valid": fixed_valid,
        "peak_lag_frames": peak_lags,
        "peak_correlations": peak_correlations,
        "peak_valid": peak_valid,
    }
    return FeatureDResult(vector=vector, quality=quality), diagnostics


def extract_feature_d(video: GrayVideo) -> tuple[FeatureDResult, FeatureDDiagnostics]:
    """Trích xuất vector D từ video ảnh xám đã giải mã."""

    feature_b_result, feature_b_diagnostics = extract_feature_b(video)
    row_activity, row_valid = row_activity_from_feature_b(feature_b_diagnostics)
    result, summary = summarize_feature_d(
        row_activity=row_activity,
        row_valid=row_valid,
        pair_valid=feature_b_diagnostics.pair_valid,
        valid_region_frames=feature_b_result.quality.valid_region_frames,
        frame_count=video.frame_count,
    )
    diagnostics = FeatureDDiagnostics(
        regions=feature_b_diagnostics.regions,
        pair_valid=feature_b_diagnostics.pair_valid,
        row_activity=row_activity,
        row_valid=row_valid,
        detrended_activity=summary["detrended_activity"],
        longest_segment_start=summary["longest_segment_start"],
        longest_segment_stop=summary["longest_segment_stop"],
        fixed_lag_correlations=summary["fixed_lag_correlations"],
        fixed_lag_valid=summary["fixed_lag_valid"],
        peak_lag_frames=summary["peak_lag_frames"],
        peak_correlations=summary["peak_correlations"],
        peak_valid=summary["peak_valid"],
    )
    return result, diagnostics


def extract_feature_d_from_path(
    video_path: str | Path,
) -> tuple[FeatureDResult, FeatureDDiagnostics, GrayVideo]:
    """Đọc file rồi trích xuất D; tên/đường dẫn không tham gia phép đo."""

    video = load_gray_video(video_path)
    result, diagnostics = extract_feature_d(video)
    return result, diagnostics, video
