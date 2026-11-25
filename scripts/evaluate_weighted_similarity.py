"""Evaluate per-group distance calibration and interpretable six-feature weights."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

from evaluate_similarity_scenarios import GROUPS, MIN_SUPPORT, _group_distances, fit_profile, load_data


SCENARIOS = ("raw_design", "normalized_equal", "normalized_semantic", "normalized_reliability")
# Prior encodes feature meaning, not measured test performance or class labels.
SEMANTIC_PRIOR = {"a": 1.0, "b": 2.0, "c": 1.0, "d": 1.5, "e": 0.25, "f": 0.5}
RAW_DESIGN = {"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0, "e": 0.5, "f": 1.0}
PAIR_SAMPLE_QUERIES = 64
PAIR_SAMPLE_CANDIDATES = 64
SEED = 20261120


def _normalize_weights(weights: dict[str, float]) -> dict[str, float]:
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("weights must have positive total")
    return {group: float(value / total) for group, value in weights.items()}


def calibrate(data: dict, profile: dict, train: np.ndarray, seed: int) -> dict:
    """Fit distance scales and reliability on unlabeled gallery videos only."""
    rng = np.random.default_rng(seed)
    full = train[np.logical_and.reduce([profile[g]["usable"][train] for g in GROUPS])]
    if len(full) <= PAIR_SAMPLE_QUERIES:
        raise ValueError("too few complete six-group gallery videos")
    sampled_queries = rng.choice(full, size=PAIR_SAMPLE_QUERIES, replace=False)
    distances = {g: [] for g in GROUPS}
    for query in sampled_queries:
        candidates = rng.choice(full[full != query], size=PAIR_SAMPLE_CANDIDATES, replace=False)
        for group in GROUPS:
            d, _ = _group_distances(data, profile, group, int(query), candidates, cosine=False)
            distances[group].extend(d[np.isfinite(d)].tolist())
    scales = {}
    reliability = {}
    quality = {}
    for group in GROUPS:
        values = np.asarray(distances[group])
        if values.size < 100 or np.median(values) <= 1e-12:
            raise ValueError(f"insufficient gallery pair distances for {group}")
        scales[group] = float(np.median(values))
        source = data["groups"][group]
        usable = profile[group]["usable"][train]
        availability = float(np.mean(usable))
        active = profile[group]["active"]
        valid_fraction = source["masks"][train][:, active].mean(axis=1)
        coverage = float(np.mean(valid_fraction[usable]))
        reliability[group] = availability * coverage
        quality[group] = {
            "gallery_usable_fraction": availability,
            "valid_dimension_fraction_among_usable": coverage,
            "reliability": reliability[group],
            "distance_pair_count": int(values.size),
            "distance_p10": float(np.quantile(values, 0.1)),
            "distance_median": scales[group],
            "distance_p90": float(np.quantile(values, 0.9)),
        }
    weights = {
        "raw_design": _normalize_weights(RAW_DESIGN),
        "normalized_equal": _normalize_weights({g: 1.0 for g in GROUPS}),
        "normalized_semantic": _normalize_weights(SEMANTIC_PRIOR),
        "normalized_reliability": _normalize_weights({g: SEMANTIC_PRIOR[g] * reliability[g] for g in GROUPS}),
    }
    return {"scales": scales, "reliability": reliability, "quality": quality,
            "weights": weights, "sampled_query_count": PAIR_SAMPLE_QUERIES,
            "sampled_candidate_count_per_query": PAIR_SAMPLE_CANDIDATES,
            "complete_gallery_count": len(full), "seed": seed}


def score_query(data: dict, profile: dict, calibration: dict, query: int,
                gallery: np.ndarray) -> dict[str, dict]:
    if not all(profile[g]["usable"][query] for g in GROUPS):
        return {scenario: {"reason": "incomplete_six_group_query", "eligible_candidates": 0,
                           "top5": []} for scenario in SCENARIOS}
    raw = {}
    fractions = {}
    for group in GROUPS:
        raw[group], fractions[group] = _group_distances(data, profile, group, query, gallery, cosine=False)
    eligible = np.logical_and.reduce([np.isfinite(raw[g]) for g in GROUPS])
    support = sum(calibration["weights"]["raw_design"][g] * fractions[g] for g in GROUPS)
    eligible &= support >= MIN_SUPPORT
    normalized = {g: raw[g] / calibration["scales"][g] for g in GROUPS}
    similarity = {g: np.exp(-np.log(2) * normalized[g]) for g in GROUPS}
    output = {}
    for scenario in SCENARIOS:
        weights = calibration["weights"][scenario]
        if scenario == "raw_design":
            score = sum(weights[g] * raw[g] for g in GROUPS)
            order_score = np.where(eligible, score, np.inf)
            order = np.argsort(order_score, kind="stable")[:5]
        else:
            score = sum(weights[g] * similarity[g] for g in GROUPS)
            order_score = np.where(eligible, -score, np.inf)
            order = np.argsort(order_score, kind="stable")[:5]
        order = order[np.isfinite(order_score[order])]
        hits = []
        for position in order:
            candidate = int(gallery[position])
            hits.append({
                "path": data["paths"][candidate], "person": int(data["people"][candidate]),
                "label": str(data["labels"][candidate]), "score": float(score[position]),
                "support": float(support[position]),
                "raw_distances": {g: float(raw[g][position]) for g in GROUPS},
                "normalized_distances": {g: float(normalized[g][position]) for g in GROUPS},
                "group_similarities": {g: float(similarity[g][position]) for g in GROUPS},
                "weighted_contributions": {g: float(weights[g] * similarity[g][position]) for g in GROUPS}
                    if scenario != "raw_design" else {g: float(weights[g] * raw[g][position]) for g in GROUPS},
                "common_dimension_fraction": {g: float(fractions[g][position]) for g in GROUPS},
            })
        output[scenario] = {"reason": "ok" if hits else "no_eligible_candidates",
                            "eligible_candidates": int(eligible.sum()), "top5": hits}
    return output


def _metrics(rows: list[dict]) -> dict:
    return {
        "queries": len(rows), "served": sum(row["served"] for row in rows),
        "top1": float(np.mean([row["top1"] for row in rows])) if rows else 0.0,
        "hit_at_5": float(np.mean([row["hit_at_5"] for row in rows])) if rows else 0.0,
        "precision_at_5": float(np.mean([row["precision_at_5"] for row in rows])) if rows else 0.0,
        "map_at_5": float(np.mean([row["ap_at_5"] for row in rows])) if rows else 0.0,
    }


def summarize(rows: list[dict]) -> dict:
    result = {}
    for scenario in SCENARIOS:
        selected = [row for row in rows if row["scenario"] == scenario]
        result[scenario] = {
            "overall": _metrics(selected),
            "by_action": {label: _metrics([row for row in selected if row["label"] == label])
                          for label in sorted({row["label"] for row in selected})},
            "by_person": {f"person{person:02d}": _metrics([row for row in selected if row["person"] == person])
                          for person in sorted({row["person"] for row in selected})},
            "by_fold": {str(fold): _metrics([row for row in selected if row["fold"] == fold]) for fold in range(5)},
            "reasons": dict(Counter(row["reason"] for row in selected)),
            "top1_confusion": {label: dict(Counter(row["top5"][0]["label"] for row in selected
                                                  if row["label"] == label and row["top5"]))
                               for label in sorted({row["label"] for row in selected})},
        }
    base = {row["path"]: row for row in rows if row["scenario"] == "raw_design"}
    people = sorted({row["person"] for row in base.values()})
    counts = np.asarray([sum(row["person"] == person for row in base.values()) for person in people])
    rng = np.random.default_rng(SEED)
    draws = rng.integers(0, len(people), size=(20000, len(people)))
    result["paired_delta_vs_raw_design"] = {}
    for scenario in SCENARIOS[1:]:
        compared = {row["path"]: row for row in rows if row["scenario"] == scenario}
        deltas = np.asarray([
            sum(compared[path]["precision_at_5"] - row["precision_at_5"]
                for path, row in base.items() if row["person"] == person)
            for person in people
        ])
        boot = deltas[draws].sum(axis=1) / counts[draws].sum(axis=1)
        result["paired_delta_vs_raw_design"][scenario] = {
            "precision_at_5_difference": float(deltas.sum() / counts.sum()),
            "person_cluster_bootstrap_95_percent_interval": np.quantile(boot, [0.025, 0.975]).tolist(),
            "better_people": int((deltas > 0).sum()), "worse_people": int((deltas < 0).sum()),
            "bootstrap_samples": len(boot), "seed": SEED,
        }
    return result


def run(input_root: Path, output: Path) -> dict:
    data = load_data(input_root)
    if len(data["paths"]) != 599 or set(data["people"]) != set(range(1, 26)) or len(set(data["labels"])) != 6:
        raise ValueError("expected all 599 KTH videos, 25 people and six actions")
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    fold_profiles = []
    for fold in range(5):
        test = np.flatnonzero((data["people"] - 1) % 5 == fold)
        train = np.flatnonzero((data["people"] - 1) % 5 != fold)
        if set(data["people"][test]) & set(data["people"][train]):
            raise AssertionError("person leakage")
        profile = fit_profile(data, train)
        calibration = calibrate(data, profile, train, SEED + fold)
        fold_profiles.append({
            "fold": fold, "test_people": sorted(set(data["people"][test].tolist())),
            "train_videos": len(train), "test_videos": len(test),
            "normalization": calibration,
            "feature_zscore": {g: {
                "fit_count_by_dimension": profile[g]["fit_counts"].tolist(),
                "active_indices": np.flatnonzero(profile[g]["active"]).tolist(),
                "mean": profile[g]["mean"].tolist(), "std": profile[g]["scale"].tolist(),
            } for g in GROUPS},
        })
        for query in test:
            results = score_query(data, profile, calibration, int(query), train)
            for scenario, scored in results.items():
                hits = scored["top5"]
                if any(set(hit["raw_distances"]) != set(GROUPS) or hit["person"] == data["people"][query]
                       for hit in hits):
                    raise AssertionError("ranked hit did not use all six groups or leaked person")
                relevance = np.asarray([hit["label"] == data["labels"][query] for hit in hits], dtype=bool)
                rank_precision = np.cumsum(relevance) / np.arange(1, len(hits) + 1)
                relevant_gallery = int(np.count_nonzero(data["labels"][train] == data["labels"][query]))
                ap = float(np.sum(rank_precision * relevance) / min(5, relevant_gallery)) if relevant_gallery else 0.0
                rows.append({
                    "fold": fold, "scenario": scenario, "path": data["paths"][query],
                    "person": int(data["people"][query]), "label": str(data["labels"][query]),
                    **scored, "served": bool(hits), "top1": float(relevance[0]) if len(hits) else 0.0,
                    "hit_at_5": float(relevance.any()), "precision_at_5": float(relevance.sum() / 5),
                    "ap_at_5": ap,
                    "query_quality": {g: {"observations": int(data["groups"][g]["counts"][query]),
                                          "observation_ratio": float(data["groups"][g]["ratios"][query]),
                                          "valid_active_dimensions": int(data["groups"][g]["masks"][query, profile[g]["active"]].sum()),
                                          "active_dimensions": int(profile[g]["active"].sum()),
                                          "usable": bool(profile[g]["usable"][query])} for g in GROUPS},
                })
        print(f"fold {fold}: calibrated on {len(train)} gallery videos; evaluated {len(test)} queries", flush=True)
    if len(rows) != 599 * len(SCENARIOS):
        raise AssertionError("incomplete scenario coverage")
    report = {
        "protocol": {
            "scenarios": list(SCENARIOS), "query_gallery_split": "five folds by person ID modulo five",
            "all_six_groups_required": True, "min_observations": 25, "min_observation_ratio": 0.5,
            "min_group_common_dimension_fraction": 0.5, "min_support": MIN_SUPPORT,
            "support_weights": RAW_DESIGN,
            "raw_group_distance": "RMS Euclidean of gallery-fitted z-scores over jointly valid coordinates",
            "group_distance_scale": "median RMS distance of sampled gallery-gallery pairs; no labels used",
            "group_similarity": "2 ** (-raw_group_distance / group_distance_scale)",
            "reliability": "gallery usable-video fraction times mean valid active-dimension fraction among usable videos",
            "semantic_prior": SEMANTIC_PRIOR, "raw_design_weights": RAW_DESIGN,
            "missing_query_metric": "zero P@5 and mAP@5; missing rank slots are nonrelevant",
            "pair_sample_queries": PAIR_SAMPLE_QUERIES,
            "pair_sample_candidates_per_query": PAIR_SAMPLE_CANDIDATES,
        },
        "inputs": {g: str(input_root / f"feature-{g}" /
                         ("all.jsonl" if g in "ef" else "all-videos.jsonl")) for g in GROUPS},
        "input_sha256": {g: hashlib.sha256((input_root / f"feature-{g}" /
                           ("all.jsonl" if g in "ef" else "all-videos.jsonl")).read_bytes()).hexdigest()
                         for g in GROUPS},
        "input_counts": {"videos": len(data["paths"]), "people": len(set(data["people"])),
                         "actions": dict(Counter(data["labels"]))},
        "summary": summarize(rows),
        "artifacts": {"profiles": "fold_profiles.json", "query_log": "query_results.jsonl"},
    }
    (output / "fold_profiles.json").write_text(json.dumps(fold_profiles, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (output / "query_results.jsonl").open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
    (output / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, default=Path("outputs/extracted-features"))
    parser.add_argument("--output", type=Path, default=Path("outputs/evaluation/weighted-similarity"))
    args = parser.parse_args()
    report = run(args.input_root, args.output)
    print(json.dumps({s: report["summary"][s]["overall"] for s in SCENARIOS}, indent=2))


if __name__ == "__main__":
    main()
