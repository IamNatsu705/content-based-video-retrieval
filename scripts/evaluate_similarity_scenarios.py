"""Run four leakage-free, person-held-out retrieval comparisons on A--F JSONL."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


GROUPS = "abcdef"
SIZES = dict(zip(GROUPS, (16, 120, 24, 84, 48, 32)))
WEIGHTS = dict(zip(GROUPS, (1.0, 1.0, 1.0, 1.0, 0.5, 1.0)))
SCENARIOS = ("fusion_euclidean", "fusion_cosine", "fusion_hellinger", "concat_euclidean")
MIN_OBSERVATIONS = 25
MIN_RATIO = 0.5
MIN_COMMON = 0.5
MIN_SUPPORT = 0.7


def _mask(group: str, quality: dict) -> np.ndarray:
    """Map extractor quality flags to the precise source vector order."""
    if group == "a":
        result = [quality["motion_statistics_valid"]] * 9
        result += [quality["center_statistics_valid"]] * 2
        result += [quality["motion_statistics_valid"]]
        result += [quality["change_statistics_valid"]] * 2
        result += [quality["bbox_statistics_valid"]] * 2
    elif group == "b":
        result = [bool(quality["histogram_valid"] and cell)
                  for cell in quality["cell_statistics_valid"] for _ in range(8)]
        result += [flag for cell in quality["cell_statistics_valid"] for flag in (cell, cell)]
    elif group == "c":
        result = []
        for row_valid, corr_valid in zip(quality["row_statistics_valid"], quality["correlation_valid"]):
            result += [row_valid, corr_valid, row_valid, row_valid]
    elif group == "d":
        result = [flag for row in quality["fixed_lag_valid"] for flag in row]
        result += [flag for row in quality["peak_valid"] for flag in (row, row)]
        result += [flag for segment in quality["segment_statistics_valid"] for flag in segment]
    elif group == "e":
        result = [flag for band in quality["projection_statistics_valid"] for flag in (band, band)]
        result += [flag for cell in quality["gray_cell_statistics_valid"] for flag in (cell, cell)]
        result += [quality["histogram_statistics_valid"]] * 16
    else:
        result = [flag for cell in quality["cell_statistics_valid"] for flag in (cell, cell)]
    mask = np.asarray(result, dtype=bool)
    if mask.size != SIZES[group]:
        raise ValueError(f"{group}: invalid mask length {mask.size}")
    return mask


def _key(path: str) -> str:
    return path.replace("\\", "/").lower()


def load_data(root: Path) -> dict:
    records = {}
    for group in GROUPS:
        filename = "all.jsonl" if group in "ef" else "all-videos.jsonl"
        path = root / f"feature-{group}" / filename
        group_records = [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]
        by_path = {_key(record["path"]): record for record in group_records}
        if len(by_path) != len(group_records):
            raise ValueError(f"duplicate paths in {path}")
        records[group] = by_path
    path_sets = [set(group_records) for group_records in records.values()]
    if any(paths != path_sets[0] for paths in path_sets[1:]):
        raise ValueError("A--F JSONL path sets do not match")
    paths = sorted(path_sets[0])
    people = []
    labels = []
    for path in paths:
        match = re.search(r"person(\d+)_", Path(path).name)
        if match is None:
            raise ValueError(f"person not found in {path}")
        people.append(int(match.group(1)))
        labels.append(Path(path).parent.name)
    data = {"paths": paths, "people": np.asarray(people), "labels": np.asarray(labels), "groups": {}}
    for group in GROUPS:
        group_records = [records[group][path] for path in paths]
        values = np.asarray([record["vector"] for record in group_records], dtype=np.float64)
        if values.shape != (len(paths), SIZES[group]) or not np.all(np.isfinite(values)):
            raise ValueError(f"invalid values in {group}")
        masks = np.stack([_mask(group, record["quality"]) for record in group_records])
        masks &= np.isfinite(values)
        count_key, ratio_key = (
            ("normalized_frame_count", "normalized_frame_ratio") if group == "e"
            else ("valid_feature_pairs", "feature_pair_ratio") if group == "f"
            else ("valid_motion_pairs", "motion_pair_ratio")
        )
        counts = np.asarray([record["quality"][count_key] for record in group_records])
        ratios = np.asarray([record["quality"][ratio_key] for record in group_records])
        data["groups"][group] = {"values": values, "masks": masks, "counts": counts, "ratios": ratios}
    return data


def fit_profile(data: dict, train: np.ndarray) -> dict:
    profile = {}
    for group in GROUPS:
        source = data["groups"][group]
        basic = (source["counts"] >= MIN_OBSERVATIONS) & (source["ratios"] >= MIN_RATIO)
        values, masks = source["values"][train], source["masks"][train]
        fit_mask = masks & basic[train, None]
        n = fit_mask.sum(axis=0)
        means = np.divide((values * fit_mask).sum(axis=0), n, out=np.zeros(values.shape[1]), where=n > 0)
        variance = np.divide((((values - means) ** 2) * fit_mask).sum(axis=0), n,
                             out=np.zeros(values.shape[1]), where=n > 0)
        scales = np.sqrt(variance)
        active = (n >= 2) & (scales > 1e-8)
        if not np.any(active):
            raise ValueError(f"no active dimensions in {group}")
        standardized = np.zeros_like(source["values"])
        standardized[:, active] = (source["values"][:, active] - means[active]) / scales[active]
        usable = basic & (source["masks"][:, active].sum(axis=1) >= np.ceil(0.5 * active.sum()))
        profile[group] = {
            "mean": means, "scale": scales, "active": active, "z": standardized,
            "usable": usable, "fit_counts": n, "basic_fit_count": int(basic[train].sum()),
        }
    return profile


def _group_distances(data: dict, profile: dict, group: str, query: int,
                     gallery: np.ndarray, cosine: bool) -> tuple[np.ndarray, np.ndarray]:
    source, fitted = data["groups"][group], profile[group]
    active = fitted["active"]
    common = source["masks"][gallery][:, active] & source["masks"][query, active]
    count = common.sum(axis=1)
    usable = fitted["usable"][gallery] & fitted["usable"][query]
    usable &= count >= np.ceil(MIN_COMMON * active.sum())
    q = fitted["z"][query, active]
    v = fitted["z"][gallery][:, active]
    distance = np.full(gallery.size, np.nan)
    if cosine:
        numerator = (v * q * common).sum(axis=1)
        vnorm = np.sqrt(((v ** 2) * common).sum(axis=1))
        qnorm = np.sqrt(((q ** 2) * common).sum(axis=1))
        usable &= (vnorm > 1e-12) & (qnorm > 1e-12)
        distance[usable] = 1 - np.clip(numerator[usable] / (vnorm[usable] * qnorm[usable]), -1, 1)
    else:
        squared = (((v - q) ** 2) * common).sum(axis=1)
        distance[usable] = np.sqrt(squared[usable] / count[usable])
    fraction = np.divide(count, max(1, int(source["masks"][query, active].sum())))
    return distance, fraction


def _hybrid_parts(data: dict, profile: dict, query: int, gallery: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    source, fitted = data["groups"]["b"], profile["b"]
    hist = source["values"][:, :96]
    qhist, vhist = hist[query], hist[gallery]
    qmass, vmass = qhist.sum(), vhist.sum(axis=1)
    hist_valid = source["masks"][query, :96].all() & source["masks"][gallery, :96].all(axis=1)
    hist_valid &= (qmass > 1e-12) & (vmass > 1e-12)
    hellinger = np.full(gallery.size, np.nan)
    if np.any(hist_valid):
        p = np.maximum(0, qhist / qmass)
        r = np.maximum(0, vhist[hist_valid] / vmass[hist_valid, None])
        hellinger[hist_valid] = np.sqrt(np.maximum(0, 1 - (np.sqrt(p) * np.sqrt(r)).sum(axis=1)))
    active = fitted["active"][96:]
    qmask = source["masks"][query, 96:][:,][active]
    vmask = source["masks"][gallery, 96:][:, active]
    common = vmask & qmask
    count = common.sum(axis=1)
    magnitude = np.full(gallery.size, np.nan)
    mag_valid = count >= max(1, int(np.ceil(0.5 * active.sum())))
    q = fitted["z"][query, 96:][active]
    v = fitted["z"][gallery, 96:][:, active]
    magnitude[mag_valid] = np.sqrt(((((v - q) ** 2) * common).sum(axis=1) / count)[mag_valid])
    usable = fitted["usable"][query] & fitted["usable"][gallery] & hist_valid & mag_valid
    return hellinger, magnitude, usable


def fit_hybrid_scales(data: dict, profile: dict, train: np.ndarray, seed: int) -> dict:
    eligible = train[profile["b"]["usable"][train] & data["groups"]["b"]["masks"][train, :96].all(axis=1)]
    rng = np.random.default_rng(seed)
    h_values, m_values = [], []
    for _ in range(12):
        query = int(rng.choice(eligible))
        gallery = rng.choice(eligible[eligible != query], size=200, replace=True)
        h, m, ok = _hybrid_parts(data, profile, query, gallery)
        h_values.extend(h[ok].tolist())
        m_values.extend(m[ok].tolist())
    hmed, mmed = float(np.median(h_values)), float(np.median(m_values))
    if min(hmed, mmed) <= 1e-12:
        raise ValueError("hybrid median calibration is zero")
    return {"histogram_median": hmed, "magnitude_median": mmed,
            "sampled_valid_pairs": len(h_values), "seed": seed}


def rank_query(data: dict, profile: dict, calibration: dict, scenario: str,
               query: int, gallery: np.ndarray) -> dict:
    query_groups = [g for g in GROUPS if profile[g]["usable"][query]]
    if len(query_groups) != len(GROUPS):
        return {"reason": "incomplete_six_group_query", "top5": [], "eligible_candidates": 0,
                "query_groups": query_groups}
    if scenario == "fusion_hellinger" and not data["groups"]["b"]["masks"][query, :96].all():
        return {"reason": "incomplete_query_histogram", "top5": [], "eligible_candidates": 0,
                "query_groups": query_groups}
    per_group, fractions = {}, {}
    hybrid_parts = None
    for group in query_groups:
        if scenario == "fusion_hellinger" and group == "b":
            h, m, ok = _hybrid_parts(data, profile, query, gallery)
            hybrid_parts = (h, m)
            d = np.full(gallery.size, np.nan)
            d[ok] = 0.5 * (h[ok] / calibration["histogram_median"] +
                           m[ok] / calibration["magnitude_median"])
            per_group[group] = d
            fractions[group] = np.ones(gallery.size)
        else:
            d, f = _group_distances(data, profile, group, query, gallery,
                                    cosine=scenario == "fusion_cosine")
            per_group[group], fractions[group] = d, f
    weighted_distance = np.zeros(gallery.size)
    weight_used = np.zeros(gallery.size)
    support_weighted = np.zeros(gallery.size)
    group_count = np.zeros(gallery.size, dtype=int)
    pooled_squared = np.zeros(gallery.size)
    pooled_dimensions = np.zeros(gallery.size)
    for group, d in per_group.items():
        valid = np.isfinite(d)
        weight = WEIGHTS[group]
        weighted_distance[valid] += weight * d[valid]
        weight_used[valid] += weight
        support_weighted[valid] += weight * fractions[group][valid]
        group_count[valid] += 1
        if scenario == "concat_euclidean":
            active = profile[group]["active"]
            query_count = int(data["groups"][group]["masks"][query, active].sum())
            common_count = fractions[group] * query_count
            pooled_squared[valid] += (d[valid] ** 2) * common_count[valid]
            pooled_dimensions[valid] += common_count[valid]
    support = support_weighted / sum(WEIGHTS.values())
    eligible = (group_count == len(GROUPS)) & (support >= MIN_SUPPORT)
    scores = np.full(gallery.size, np.inf)
    if scenario == "concat_euclidean":
        scores[eligible] = np.sqrt(pooled_squared[eligible] / pooled_dimensions[eligible])
    else:
        scores[eligible] = weighted_distance[eligible] / weight_used[eligible]
    indices = np.argsort(scores, kind="stable")[:5]
    indices = indices[np.isfinite(scores[indices])]
    top = []
    for position in indices:
        candidate = int(gallery[position])
        top.append({"path": data["paths"][candidate], "person": int(data["people"][candidate]),
                    "label": str(data["labels"][candidate]), "distance": float(scores[position]),
                    "support": float(support[position]),
                    "group_distances": {g: float(d[position]) for g, d in per_group.items() if np.isfinite(d[position])},
                    "group_common_fraction": {g: float(fractions[g][position]) for g, d in per_group.items()
                                              if np.isfinite(d[position])}})
        if hybrid_parts is not None:
            top[-1]["hybrid_components"] = {
                "hellinger": float(hybrid_parts[0][position]),
                "magnitude_rms_z": float(hybrid_parts[1][position]),
                "histogram_calibrated": float(hybrid_parts[0][position] / calibration["histogram_median"]),
                "magnitude_calibrated": float(hybrid_parts[1][position] / calibration["magnitude_median"]),
            }
    return {"reason": "ok" if top else "no_eligible_candidates", "top5": top,
            "eligible_candidates": int(eligible.sum()), "query_groups": query_groups}


def summarize(rows: list[dict]) -> dict:
    output = {}
    for scenario in SCENARIOS:
        selected = [row for row in rows if row["scenario"] == scenario]
        def metrics(group: list[dict]) -> dict:
            return {
                "queries": len(group), "served": sum(row["served"] for row in group),
                "full_top5": sum(len(row["top5"]) == 5 for row in group),
                "top1": float(np.mean([row["top1"] for row in group])) if group else 0.0,
                "hit_at_5": float(np.mean([row["hit_at_5"] for row in group])) if group else 0.0,
                "precision_at_5": float(np.mean([row["precision_at_5"] for row in group])) if group else 0.0,
                "map_at_5": float(np.mean([row["ap_at_5"] for row in group])) if group else 0.0,
            }
        output[scenario] = {
            "overall": metrics(selected),
            "by_fold": {str(fold): metrics([row for row in selected if row["fold"] == fold])
                        for fold in range(5)},
            "by_action": {action: metrics([row for row in selected if row["label"] == action])
                          for action in sorted({row["label"] for row in selected})},
            "by_person": {f"person{person:02d}": metrics([row for row in selected if row["person"] == person])
                          for person in sorted({row["person"] for row in selected})},
            "reasons": dict(Counter(row["reason"] for row in selected)),
            "top1_confusion": {action: dict(Counter(row["top5"][0]["label"] for row in selected
                                                   if row["label"] == action and row["top5"]))
                               for action in sorted({row["label"] for row in selected})},
        }
    common = {row["path"] for row in rows if row["scenario"] == SCENARIOS[0] and row["served"]}
    for scenario in SCENARIOS[1:]:
        common &= {row["path"] for row in rows if row["scenario"] == scenario and row["served"]}
    output["common_served"] = {scenario: {
        "queries": len(common),
        "precision_at_5": float(np.mean([row["precision_at_5"] for row in rows
                                        if row["scenario"] == scenario and row["path"] in common])) if common else 0.0,
        "map_at_5": float(np.mean([row["ap_at_5"] for row in rows
                                   if row["scenario"] == scenario and row["path"] in common])) if common else 0.0,
    } for scenario in SCENARIOS}
    baseline = {row["path"]: row for row in rows if row["scenario"] == "fusion_euclidean"}
    people = sorted({row["person"] for row in baseline.values()})
    rng = np.random.default_rng(20261120)
    draws = rng.integers(0, len(people), size=(20000, len(people)))
    n = np.asarray([sum(row["person"] == person for row in baseline.values()) for person in people])
    output["paired_delta_vs_fusion_euclidean"] = {}
    for scenario in SCENARIOS[1:]:
        comparison = {row["path"]: row for row in rows if row["scenario"] == scenario}
        person_deltas = np.asarray([
            sum(comparison[path]["precision_at_5"] - row["precision_at_5"]
                for path, row in baseline.items() if row["person"] == person)
            for person in people
        ])
        boot = person_deltas[draws].sum(axis=1) / n[draws].sum(axis=1)
        output["paired_delta_vs_fusion_euclidean"][scenario] = {
            "precision_at_5_difference": float(person_deltas.sum() / n.sum()),
            "person_cluster_bootstrap_95_percent_interval": np.quantile(boot, [0.025, 0.975]).tolist(),
            "better_people": int((person_deltas > 0).sum()),
            "worse_people": int((person_deltas < 0).sum()),
            "bootstrap_samples": len(boot), "seed": 20261120,
        }
    return output


def run(root: Path, output: Path) -> dict:
    data = load_data(root)
    if (len(data["paths"]) != 599 or set(data["people"]) != set(range(1, 26)) or
            set(data["labels"]) != {"boxing", "handclapping", "handwaving", "jogging", "running", "walking"}):
        raise ValueError("expected 599 KTH videos, all 25 people and all six actions")
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    profiles = []
    for fold in range(5):
        test = np.flatnonzero((data["people"] - 1) % 5 == fold)
        train = np.flatnonzero((data["people"] - 1) % 5 != fold)
        if set(data["people"][train]) & set(data["people"][test]):
            raise AssertionError("person leakage across query and gallery")
        profile = fit_profile(data, train)
        calibration = fit_hybrid_scales(data, profile, train, seed=20261120 + fold)
        profiles.append({
            "fold": fold, "test_people": sorted(set(data["people"][test].tolist())),
            "train_videos": len(train), "test_videos": len(test),
            "train_actions": dict(Counter(data["labels"][train])),
            "test_actions": dict(Counter(data["labels"][test])),
            "hybrid_calibration": calibration,
            "groups": {g: {"fit_video_count": profile[g]["basic_fit_count"],
                           "active_indices": np.flatnonzero(profile[g]["active"]).tolist(),
                           "valid_fit_counts": profile[g]["fit_counts"].tolist(),
                           "means": profile[g]["mean"].tolist(), "scales": profile[g]["scale"].tolist(),
                           "usable_train": int(profile[g]["usable"][train].sum()),
                           "usable_test": int(profile[g]["usable"][test].sum())} for g in GROUPS},
        })
        for query in test:
            for scenario in SCENARIOS:
                result = rank_query(data, profile, calibration, scenario, int(query), train)
                top = result["top5"]
                if any(item["person"] == data["people"][query] or item["path"] == data["paths"][query]
                       for item in top):
                    raise AssertionError("query person leaked into Top-5")
                if any(set(item["group_distances"]) != set(GROUPS) for item in top):
                    raise AssertionError("ranked result does not use all six feature groups")
                relevance = np.asarray([item["label"] == data["labels"][query] for item in top], dtype=bool)
                precision = float(relevance.sum() / 5)
                rank_precision = np.cumsum(relevance) / np.arange(1, len(top) + 1)
                relevant_gallery = int(np.sum(data["labels"][train] == data["labels"][query]))
                ap = float(np.sum(rank_precision * relevance) / min(5, relevant_gallery)) if relevant_gallery else 0.0
                rows.append({
                    "fold": fold, "scenario": scenario, "path": data["paths"][query],
                    "person": int(data["people"][query]), "label": str(data["labels"][query]),
                    **result, "served": bool(top), "top1": float(bool(relevance[0])) if len(top) else 0.0,
                    "hit_at_5": float(relevance.any()), "precision_at_5": precision, "ap_at_5": ap,
                    "relevant_gallery_count": relevant_gallery,
                    "query_quality": {g: {
                        "observations": int(data["groups"][g]["counts"][query]),
                        "observation_ratio": float(data["groups"][g]["ratios"][query]),
                        "valid_active_dimensions": int(data["groups"][g]["masks"][query, profile[g]["active"]].sum()),
                        "active_dimensions": int(profile[g]["active"].sum()),
                        "usable": bool(profile[g]["usable"][query]),
                    } for g in GROUPS},
                })
        print(f"fold {fold}: {len(test)} queries, {len(train)} gallery videos", flush=True)
    report = {
        "protocol": {"description": "5 folds by person id modulo 5; five held-out people are queries, other 20 form gallery",
                     "scenarios": list(SCENARIOS), "fit": "training gallery only, valid observations only",
                     "thresholds": {"min_observations": MIN_OBSERVATIONS, "min_observation_ratio": MIN_RATIO,
                                    "min_group_dimension_fraction": 0.5, "min_common_dimension_fraction": MIN_COMMON,
                                    "min_fusion_support": MIN_SUPPORT},
                     "fusion_weights": WEIGHTS, "all_six_groups_required": True,
                     "concat_euclidean": "RMS over all jointly valid z-scored coordinates; each group must pass its own gate",
                     "k": 5,
                     "missing_retrievals": "score zero in P@5/mAP@5; top5 slots not returned count as nonrelevant"},
        "inputs": {g: str(root / f"feature-{g}" / ("all.jsonl" if g in "ef" else "all-videos.jsonl")) for g in GROUPS},
        "input_sha256": {g: hashlib.sha256((root / f"feature-{g}" /
                           ("all.jsonl" if g in "ef" else "all-videos.jsonl")).read_bytes()).hexdigest()
                         for g in GROUPS},
        "input_counts": {"videos": len(data["paths"]), "people": len(set(data["people"])),
                         "actions": dict(Counter(data["labels"]))},
        "summary": summarize(rows),
        "artifacts": {"profiles": "fold_profiles.json", "query_log": "query_results.jsonl"},
    }
    if len(rows) != len(data["paths"]) * len(SCENARIOS):
        raise AssertionError("experiment did not cover every query and scenario")
    (output / "fold_profiles.json").write_text(json.dumps(profiles, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (output / "query_results.jsonl").open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
    (output / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, default=Path("outputs/extracted-features"))
    parser.add_argument("--output", type=Path, default=Path("outputs/evaluation/similarity-scenarios"))
    arguments = parser.parse_args()
    report = run(arguments.input_root, arguments.output)
    print(json.dumps({name: report["summary"][name]["overall"] for name in SCENARIOS}, indent=2))


if __name__ == "__main__":
    main()
