"""Evaluate retrieval effectiveness of feature group D from a JSONL export."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


PERSON_PATTERN = re.compile(r"(person\d+)", re.IGNORECASE)
FIXED_LAGS = (3, 5, 8, 12, 16, 24, 32, 48)


def _identity(path: str) -> tuple[str, str]:
    video_path = Path(path)
    label = video_path.parent.name
    match = PERSON_PATTERN.search(video_path.name)
    person = match.group(1).lower() if match else "unknown"
    return label, person


def _metrics(
    vectors: np.ndarray,
    labels: np.ndarray,
    people: np.ndarray,
    *,
    exclude_same_person: bool,
    k: int = 5,
) -> dict[str, object]:
    class_precision: dict[str, list[float]] = defaultdict(list)
    top1: list[float] = []
    hit: list[float] = []
    precision: list[float] = []
    average_precision: list[float] = []
    random_precision: list[float] = []
    top1_confusion: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for query_index in range(vectors.shape[0]):
        candidate = np.ones(vectors.shape[0], dtype=bool)
        candidate[query_index] = False
        if exclude_same_person:
            candidate &= people != people[query_index]
        candidate_indices = np.flatnonzero(candidate)
        distances = np.linalg.norm(vectors[candidate_indices] - vectors[query_index], axis=1)
        ranking = candidate_indices[np.argsort(distances, kind="stable")[:k]]
        relevant = labels[ranking] == labels[query_index]
        precision_value = float(np.mean(relevant))
        top1.append(float(relevant[0]))
        hit.append(float(np.any(relevant)))
        precision.append(precision_value)
        class_precision[str(labels[query_index])].append(precision_value)
        precision_by_rank = np.cumsum(relevant) / np.arange(1, relevant.size + 1)
        relevant_candidates = int(np.count_nonzero(labels[candidate] == labels[query_index]))
        random_precision.append(relevant_candidates / candidate_indices.size)
        top1_confusion[str(labels[query_index])][str(labels[ranking[0]])] += 1
        denominator = min(k, relevant_candidates)
        average_precision.append(
            float(np.sum(precision_by_rank * relevant) / denominator)
            if denominator
            else 0.0
        )

    precision_at_5 = float(np.mean(precision))
    random_expected = float(np.mean(random_precision))
    return {
        "queries": int(vectors.shape[0]),
        "exclude_same_person": exclude_same_person,
        "top1_accuracy": float(np.mean(top1)),
        "hit_rate_at_5": float(np.mean(hit)),
        "precision_at_5": precision_at_5,
        "random_expected_precision_at_5": random_expected,
        "precision_lift_over_random": precision_at_5 / random_expected,
        "map_at_5": float(np.mean(average_precision)),
        "precision_at_5_by_class": {
            label: float(np.mean(values))
            for label, values in sorted(class_precision.items())
        },
        "top1_confusion": {
            expected: dict(sorted(predicted.items()))
            for expected, predicted in sorted(top1_confusion.items())
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Feature D JSONL file")
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()

    records = [
        json.loads(line)
        for line in arguments.input.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    vectors = np.asarray([record["vector"] for record in records], dtype=np.float64)
    identities = [_identity(str(record["path"])) for record in records]
    labels = np.asarray([item[0] for item in identities])
    people = np.asarray([item[1] for item in identities])

    means = np.mean(vectors, axis=0)
    scales = np.std(vectors, axis=0, ddof=0)
    usable = scales > 1e-8
    standardized = np.zeros_like(vectors)
    standardized[:, usable] = (vectors[:, usable] - means[usable]) / scales[usable]

    elapsed = np.asarray([record["elapsed_seconds"] for record in records], dtype=float)
    motion_coverage = np.asarray(
        [record["quality"]["motion_pair_ratio"] for record in records],
        dtype=float,
    )
    region_coverage = np.asarray(
        [record["quality"]["region_frame_ratio"] for record in records],
        dtype=float,
    )
    row_coverage = np.asarray(
        [record["quality"]["row_observation_ratios"] for record in records],
        dtype=float,
    )
    longest_lengths = np.asarray(
        [record["quality"]["longest_segment_length"] for record in records],
        dtype=float,
    )
    pair_counts = np.asarray(
        [record["quality"]["pair_count"] for record in records],
        dtype=float,
    )
    longest_ratios = longest_lengths / np.maximum(pair_counts[:, None], 1.0)
    fixed_valid = np.asarray(
        [record["quality"]["fixed_lag_valid"] for record in records],
        dtype=bool,
    )
    peak_valid = np.asarray(
        [record["quality"]["peak_valid"] for record in records],
        dtype=bool,
    )
    peak_lags = np.asarray(
        [record["quality"]["peak_lag_frames"] for record in records],
        dtype=int,
    )
    segment_valid = np.asarray(
        [record["quality"]["segment_statistics_valid"] for record in records],
        dtype=bool,
    )
    valid_peak_lags = peak_lags[peak_valid]
    peak_distribution = Counter(int(value) for value in valid_peak_lags)

    report = {
        "input": arguments.input.as_posix(),
        "videos": len(records),
        "dimensions": int(vectors.shape[1]),
        "standardization": "dataset-wide z-score per D dimension; no labels used",
        "constant_dimensions": [int(index) for index in np.flatnonzero(~usable)],
        "coverage": {
            "region_frame_ratio_mean": float(np.mean(region_coverage)),
            "motion_pair_ratio_mean": float(np.mean(motion_coverage)),
            "motion_pair_ratio_min": float(np.min(motion_coverage)),
            "motion_pair_ratio_p05": float(np.quantile(motion_coverage, 0.05)),
            "motion_pair_ratio_p50": float(np.quantile(motion_coverage, 0.50)),
            "videos_below_50_percent_motion_coverage": int(np.count_nonzero(motion_coverage < 0.5)),
            "videos_below_80_percent_motion_coverage": int(np.count_nonzero(motion_coverage < 0.8)),
            "row_observation_ratio_mean": float(np.mean(row_coverage)),
            "longest_segment_length_mean": float(np.mean(longest_lengths)),
            "longest_segment_ratio_mean": float(np.mean(longest_ratios)),
            "longest_segment_ratio_min": float(np.min(longest_ratios)),
            "fixed_lag_valid": int(np.count_nonzero(fixed_valid)),
            "fixed_lag_possible": int(fixed_valid.size),
            "fixed_lag_valid_ratio_by_lag": {
                str(lag): float(value)
                for lag, value in zip(FIXED_LAGS, np.mean(fixed_valid, axis=(0, 1)), strict=True)
            },
            "peak_valid": int(np.count_nonzero(peak_valid)),
            "peak_possible": int(peak_valid.size),
            "videos_without_any_valid_peak": int(np.count_nonzero(~np.any(peak_valid, axis=1))),
            "peak_lag_distribution": {
                str(lag): count for lag, count in sorted(peak_distribution.items())
            },
            "segment_statistics_valid": int(np.count_nonzero(segment_valid)),
            "segment_statistics_possible": int(segment_valid.size),
            "lowest_motion_coverage": [
                {
                    "path": str(records[index]["path"]),
                    "ratio": float(motion_coverage[index]),
                }
                for index in np.argsort(motion_coverage)[:10]
            ],
            "shortest_longest_segment_ratio": [
                {
                    "path": str(records[video_index]["path"]),
                    "row": int(row),
                    "ratio": float(longest_ratios[video_index, row]),
                    "length": int(longest_lengths[video_index, row]),
                }
                for video_index, row in (
                    np.unravel_index(index, longest_ratios.shape)
                    for index in np.argsort(longest_ratios, axis=None)[:10]
                )
            ],
        },
        "performance": {
            "total_seconds_from_records": float(np.sum(elapsed)),
            "mean_seconds_per_video": float(np.mean(elapsed)),
            "p95_seconds_per_video": float(np.quantile(elapsed, 0.95)),
        },
        "retrieval_all_other_videos": _metrics(
            standardized,
            labels,
            people,
            exclude_same_person=False,
        ),
        "retrieval_cross_person": _metrics(
            standardized,
            labels,
            people,
            exclude_same_person=True,
        ),
    }
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
