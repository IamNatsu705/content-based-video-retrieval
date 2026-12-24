"""Nạp sáu nhóm đặc trưng được xuất độc lập vào một danh mục đã xác minh."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

from cbvr.features.combined import (
    GROUPS,
    GROUP_SIZES,
    observation_summary,
    validity_mask,
)


EXPORT_NAMES = {
    "a": "all-videos.jsonl",
    "b": "all-videos.jsonl",
    "c": "all-videos.jsonl",
    "d": "all-videos.jsonl",
    "e": "all.jsonl",
    "f": "all.jsonl",
}


def canonical_id(value: str) -> str:
    """Chuẩn hóa dấu phân cách và hoa/thường cho ID mà không đưa ID vào phép tính đặc trưng."""

    return value.replace("\\", "/").casefold()


@dataclass(frozen=True, slots=True)
class GroupMatrix:
    vectors: np.ndarray
    valid: np.ndarray
    counts: np.ndarray
    ratios: np.ndarray
    quality: tuple[dict[str, object], ...]


@dataclass(frozen=True, slots=True)
class Catalog:
    video_ids: tuple[str, ...]
    inputs: tuple[dict[str, object], ...]
    groups: dict[str, GroupMatrix]

    def __post_init__(self) -> None:
        size = len(self.video_ids)
        if not size or len(set(self.video_ids)) != size or len(self.inputs) != size:
            raise ValueError("Catalog IDs must be non-empty and unique")
        if tuple(self.groups) != GROUPS:
            raise ValueError("Catalog groups must be ordered A through F")
        for group, matrix in self.groups.items():
            expected = (size, GROUP_SIZES[group])
            if matrix.vectors.shape != expected or matrix.valid.shape != expected:
                raise ValueError(f"Feature {group.upper()} does not have shape {expected}")
            if matrix.counts.shape != (size,) or matrix.ratios.shape != (size,):
                raise ValueError(f"Feature {group.upper()} quality rows do not align")
            if not np.all(np.isfinite(matrix.vectors)):
                raise ValueError(f"Feature {group.upper()} contains non-finite values")


def _read_jsonl(path: Path) -> list[dict[str, object]]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing feature export: {path}")
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def load_catalog(root: str | Path) -> Catalog:
    """Nạp dữ liệu A–F đã xuất và từ chối bản trùng, lệch lược đồ hoặc khác tập đường dẫn."""

    root = Path(root)
    records: dict[str, dict[str, dict[str, object]]] = {}
    display_ids: dict[str, str] = {}
    for group in GROUPS:
        rows = _read_jsonl(root / f"feature-{group}" / EXPORT_NAMES[group])
        indexed: dict[str, dict[str, object]] = {}
        for row in rows:
            key = canonical_id(str(row["path"]))
            if key in indexed:
                raise ValueError(f"Duplicate video path in feature {group.upper()}: {key}")
            indexed[key] = row
            display_ids.setdefault(key, str(row["path"]).replace("\\", "/"))
        records[group] = indexed

    path_sets = [set(records[group]) for group in GROUPS]
    if any(paths != path_sets[0] for paths in path_sets[1:]):
        raise ValueError("A--F feature exports do not contain the same video IDs")
    keys = sorted(path_sets[0])
    video_ids = tuple(display_ids[key] for key in keys)
    inputs = tuple(dict(records["a"][key]["input"]) for key in keys)

    groups: dict[str, GroupMatrix] = {}
    for group in GROUPS:
        rows = [records[group][key] for key in keys]
        vectors = np.asarray([row["vector"] for row in rows], dtype=np.float64)
        if vectors.shape != (len(keys), GROUP_SIZES[group]):
            raise ValueError(f"Feature {group.upper()} has an invalid vector shape")
        quality = tuple(dict(row["quality"]) for row in rows)
        valid = np.stack([validity_mask(group, item) for item in quality])
        counts, ratios = zip(
            *(observation_summary(group, item) for item in quality),
            strict=True,
        )
        groups[group] = GroupMatrix(
            vectors=vectors,
            valid=valid & np.isfinite(vectors),
            counts=np.asarray(counts, dtype=np.int32),
            ratios=np.asarray(ratios, dtype=np.float64),
            quality=quality,
        )
    return Catalog(video_ids=video_ids, inputs=inputs, groups=groups)
