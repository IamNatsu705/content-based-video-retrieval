"""Extract and validate the six immutable CBVR feature groups together.

This module is deliberately a thin coordinator.  Every numerical definition
continues to live in its independently tested A--F module; the coordinator
only avoids decoding the video six times and exposes a stable runtime record.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from time import perf_counter
from typing import Final

import numpy as np

from .feature_a import FEATURE_A_NAMES, extract_feature_a
from .feature_b import FEATURE_B_NAMES, extract_feature_b
from .feature_c import FEATURE_C_NAMES, extract_feature_c
from .feature_d import FEATURE_D_NAMES, extract_feature_d
from .feature_e import FEATURE_E_NAMES, extract_feature_e
from .feature_f import FEATURE_F_NAMES, extract_feature_f
from ..preprocessing.video_reader import GrayVideo, load_gray_video
from ..preprocessing.query_video import load_query_video


GROUPS: Final[tuple[str, ...]] = ("a", "b", "c", "d", "e", "f")
GROUP_SIZES: Final[dict[str, int]] = dict(zip(GROUPS, (16, 120, 24, 84, 48, 32)))
GROUP_NAMES: Final[dict[str, tuple[str, ...]]] = {
    "a": FEATURE_A_NAMES,
    "b": FEATURE_B_NAMES,
    "c": FEATURE_C_NAMES,
    "d": FEATURE_D_NAMES,
    "e": FEATURE_E_NAMES,
    "f": FEATURE_F_NAMES,
}


def validity_mask(group: str, quality: dict[str, object]) -> np.ndarray:
    """Map quality flags to the exact vector order without treating zero as missing."""

    group = group.lower()
    if group == "a":
        values = [quality["motion_statistics_valid"]] * 9
        values += [quality["center_statistics_valid"]] * 2
        values += [quality["motion_statistics_valid"]]
        values += [quality["change_statistics_valid"]] * 2
        values += [quality["bbox_statistics_valid"]] * 2
    elif group == "b":
        values = [
            bool(quality["histogram_valid"] and cell)
            for cell in quality["cell_statistics_valid"]
            for _ in range(8)
        ]
        values += [
            flag
            for cell in quality["cell_statistics_valid"]
            for flag in (cell, cell)
        ]
    elif group == "c":
        values = []
        for row_valid, correlation_valid in zip(
            quality["row_statistics_valid"],
            quality["correlation_valid"],
            strict=True,
        ):
            values += [row_valid, correlation_valid, row_valid, row_valid]
    elif group == "d":
        values = [flag for row in quality["fixed_lag_valid"] for flag in row]
        values += [flag for row in quality["peak_valid"] for flag in (row, row)]
        values += [
            flag
            for segment in quality["segment_statistics_valid"]
            for flag in segment
        ]
    elif group == "e":
        values = [
            flag
            for band in quality["projection_statistics_valid"]
            for flag in (band, band)
        ]
        values += [
            flag
            for cell in quality["gray_cell_statistics_valid"]
            for flag in (cell, cell)
        ]
        values += [quality["histogram_statistics_valid"]] * 16
    elif group == "f":
        values = [
            flag
            for cell in quality["cell_statistics_valid"]
            for flag in (cell, cell)
        ]
    else:
        raise ValueError(f"Unknown feature group: {group}")

    mask = np.asarray(values, dtype=bool)
    expected = GROUP_SIZES[group]
    if mask.shape != (expected,):
        raise ValueError(
            f"Feature {group.upper()} validity has shape {mask.shape}, expected ({expected},)"
        )
    return mask


def observation_summary(group: str, quality: dict[str, object]) -> tuple[int, float]:
    """Return the content-derived observation count and ratio used by search gates."""

    if group == "e":
        keys = ("normalized_frame_count", "normalized_frame_ratio")
    elif group == "f":
        keys = ("valid_feature_pairs", "feature_pair_ratio")
    else:
        keys = ("valid_motion_pairs", "motion_pair_ratio")
    return int(quality[keys[0]]), float(quality[keys[1]])


@dataclass(frozen=True, slots=True)
class FeatureGroup:
    vector: np.ndarray
    valid: np.ndarray
    quality: dict[str, object]
    names: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.vector.shape != self.valid.shape or self.vector.shape != (len(self.names),):
            raise ValueError("Feature vector, validity mask and names do not align")
        if not np.all(np.isfinite(self.vector)):
            raise ValueError("Feature vectors must contain only finite values")

    def to_dict(self) -> dict[str, object]:
        return {
            "dimension": len(self.names),
            "vector": self.vector.astype(float).tolist(),
            "valid": self.valid.tolist(),
            "named_values": dict(zip(self.names, self.vector.astype(float), strict=True)),
            "quality": self.quality,
        }


@dataclass(frozen=True, slots=True)
class CombinedFeatures:
    groups: dict[str, FeatureGroup]
    frame_count: int
    fps: float
    height: int
    width: int
    elapsed_seconds: float
    preprocessing: dict[str, object] = field(default_factory=dict)
    decode_seconds: float = 0.0

    def __post_init__(self) -> None:
        if tuple(self.groups) != GROUPS:
            raise ValueError("Combined feature groups must be ordered A through F")

    def to_dict(self) -> dict[str, object]:
        return {
            "input": {
                "frame_count": self.frame_count,
                "pair_count": self.frame_count - 1,
                "fps": self.fps,
                "height": self.height,
                "width": self.width,
            },
            "groups": {group: value.to_dict() for group, value in self.groups.items()},
            "elapsed_seconds": self.elapsed_seconds,
            "decode_seconds": self.decode_seconds,
            "preprocessing": self.preprocessing,
        }


def extract_all(video: GrayVideo, *, observer=None) -> CombinedFeatures:
    """Extract A--F from one decoded video, keeping each vector independent."""

    started = perf_counter()
    extractors = (
        extract_feature_a,
        extract_feature_b,
        extract_feature_c,
        extract_feature_d,
        extract_feature_e,
        extract_feature_f,
    )
    groups: dict[str, FeatureGroup] = {}
    for group, extractor in zip(GROUPS, extractors, strict=True):
        result, diagnostics = extractor(video)
        if observer is not None:
            observer(group, video, diagnostics)
        quality = asdict(result.quality)
        vector = np.asarray(result.vector, dtype=np.float64)
        groups[group] = FeatureGroup(
            vector=vector,
            valid=validity_mask(group, quality),
            quality=quality,
            names=GROUP_NAMES[group],
        )
    return CombinedFeatures(
        groups=groups,
        frame_count=video.frame_count,
        fps=video.fps,
        height=int(video.frames.shape[1]),
        width=int(video.frames.shape[2]),
        elapsed_seconds=perf_counter() - started,
        preprocessing=video.preprocessing,
    )


def extract_all_from_path(video_path: str | Path, *, observer=None) -> CombinedFeatures:
    """Decode one file and extract all groups; the path is never used numerically."""

    return extract_all(load_gray_video(video_path), observer=observer)


def extract_query_from_path(video_path: str | Path, *, observer=None) -> CombinedFeatures:
    """Adapt a new query without changing the catalog extractor or A--F formulas."""
    started = perf_counter()
    video = load_query_video(video_path)
    decode_seconds = perf_counter() - started
    return replace(extract_all(video, observer=observer), decode_seconds=decode_seconds)
