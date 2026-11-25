"""Explain every A--F coordinate for one pair using a saved evaluation fold."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

import numpy as np

from evaluate_similarity_scenarios import GROUPS, MIN_COMMON, MIN_OBSERVATIONS, MIN_RATIO, MIN_SUPPORT, _mask


ROOT = Path(__file__).resolve().parents[1]
INPUT_ROOT = ROOT / "outputs" / "extracted-features"
EVALUATION_ROOT = ROOT / "outputs" / "evaluation" / "weighted-similarity"


def records_for_pair(input_root: Path, paths: tuple[str, str]) -> tuple[dict, dict[str, Path]]:
    records = {}
    source_files = {}
    for group in GROUPS:
        source = input_root / f"feature-{group}" / ("all.jsonl" if group in "ef" else "all-videos.jsonl")
        source_files[group] = source
        found = {}
        with source.open(encoding="utf-8") as handle:
            for line in handle:
                if any(path in line for path in paths):
                    row = json.loads(line)
                    if row["path"] in paths:
                        found[row["path"]] = row
        if set(found) != set(paths):
            raise ValueError(f"Missing pair in feature {group.upper()}: {set(paths) - set(found)}")
        records[group] = found
    return records, source_files


def inspect_pair(query: str, candidate: str, output: Path,
                 input_root: Path = INPUT_ROOT, evaluation_root: Path = EVALUATION_ROOT) -> dict:
    if query == candidate:
        raise ValueError("Query and candidate must be different videos")
    person_match = re.search(r"person(\d+)_", Path(query).name)
    if not person_match:
        raise ValueError("Cannot identify query person")
    fold = (int(person_match.group(1)) - 1) % 5
    profiles = json.loads((evaluation_root / "fold_profiles.json").read_text(encoding="utf-8"))
    saved = next(item for item in profiles if item["fold"] == fold)
    reference = json.loads((evaluation_root / "summary.json").read_text(encoding="utf-8"))
    records, source_files = records_for_pair(input_root, (query, candidate))
    for group, source in source_files.items():
        actual = hashlib.sha256(source.read_bytes()).hexdigest()
        if actual != reference["input_sha256"][group]:
            raise ValueError(f"Feature {group.upper()} changed since calibration; rerun evaluation")

    fields = []
    groups = {}
    for group in GROUPS:
        q_record, c_record = records[group][query], records[group][candidate]
        q = np.asarray(q_record["vector"], dtype=float)
        c = np.asarray(c_record["vector"], dtype=float)
        names = list(q_record["named_values"])
        if names != list(c_record["named_values"]) or len(names) != len(q):
            raise ValueError(f"Feature {group.upper()} field names do not align")
        if not np.allclose(q, list(q_record["named_values"].values())) or not np.allclose(c, list(c_record["named_values"].values())):
            raise ValueError(f"Feature {group.upper()} named values do not align with vector")
        q_mask, c_mask = _mask(group, q_record["quality"]), _mask(group, c_record["quality"])
        fit = saved["feature_zscore"][group]
        active = np.zeros(len(q), dtype=bool)
        active[fit["active_indices"]] = True
        std = np.asarray(fit["std"], dtype=float)
        used = active & q_mask & c_mask
        z_delta = np.full(len(q), np.nan)
        z_delta[used] = (c[used] - q[used]) / std[used]
        squared = z_delta[used] ** 2
        square_sum = float(squared.sum())
        common_count = int(used.sum())
        q_common = int((active & q_mask).sum())
        c_common = int((active & c_mask).sum())
        q_quality, c_quality = q_record["quality"], c_record["quality"]
        count_key, ratio_key = (
            ("normalized_frame_count", "normalized_frame_ratio") if group == "e"
            else ("valid_feature_pairs", "feature_pair_ratio") if group == "f"
            else ("valid_motion_pairs", "motion_pair_ratio")
        )
        minimum = int(np.ceil(MIN_COMMON * active.sum()))
        q_usable = q_quality[count_key] >= MIN_OBSERVATIONS and q_quality[ratio_key] >= MIN_RATIO and q_common >= minimum
        c_usable = c_quality[count_key] >= MIN_OBSERVATIONS and c_quality[ratio_key] >= MIN_RATIO and c_common >= minimum
        pair_usable = bool(q_usable and c_usable and common_count >= minimum)
        d = float(np.sqrt(square_sum / common_count)) if pair_usable else None
        median = float(saved["normalization"]["scales"][group])
        u = d / median if d is not None else None
        similarity = float(2 ** (-u)) if u is not None else None
        support_fraction = common_count / q_common if q_common else 0.0
        groups[group] = {
            "total_dimensions": len(q), "active_dimensions": int(active.sum()),
            "query_valid_active": q_common, "candidate_valid_active": c_common,
            "common_dimensions": common_count, "query_observations": int(q_quality[count_key]),
            "candidate_observations": int(c_quality[count_key]),
            "query_observation_ratio": float(q_quality[ratio_key]),
            "candidate_observation_ratio": float(c_quality[ratio_key]),
            "query_usable": bool(q_usable), "candidate_usable": bool(c_usable),
            "pair_usable": pair_usable, "squared_z_delta_sum": square_sum,
            "distance_rms_z": d, "gallery_pair_median": median,
            "normalized_distance": u, "group_similarity": similarity,
            "common_fraction_of_query": support_fraction,
        }
        for index, name in enumerate(names):
            if not active[index]:
                status = "inactive_in_gallery"
            elif not q_mask[index] and not c_mask[index]:
                status = "invalid_both"
            elif not q_mask[index]:
                status = "invalid_query"
            elif not c_mask[index]:
                status = "invalid_candidate"
            else:
                status = "used"
            sq = float(z_delta[index] ** 2) if used[index] else None
            fields.append({
                "group": group.upper(), "index_1based": index + 1, "field": name,
                "query_value": float(q[index]), "candidate_value": float(c[index]),
                "raw_delta_candidate_minus_query": float(c[index] - q[index]),
                "absolute_raw_distance": float(abs(c[index] - q[index])),
                "query_valid": bool(q_mask[index]), "candidate_valid": bool(c_mask[index]),
                "active_in_gallery": bool(active[index]), "status": status,
                "gallery_mean": float(fit["mean"][index]), "gallery_std": float(std[index]),
                "z_delta": float(z_delta[index]) if used[index] else None,
                "absolute_z_distance": float(abs(z_delta[index])) if used[index] else None,
                "z_delta_squared": sq,
                "share_of_group_squared_distance": sq / square_sum if sq is not None and square_sum > 0 else None,
            })

    weights = saved["normalization"]["weights"]
    support = sum(weights["raw_design"][g] * groups[g]["common_fraction_of_query"] for g in GROUPS)
    eligible = all(groups[g]["pair_usable"] for g in GROUPS) and support >= MIN_SUPPORT
    scores = {}
    if eligible:
        for scenario, scenario_weights in weights.items():
            by_group = {g: float(scenario_weights[g] * (groups[g]["distance_rms_z"] if scenario == "raw_design" else groups[g]["group_similarity"])) for g in GROUPS}
            scores[scenario] = {"score": sum(by_group.values()), "contributions": by_group,
                                "higher_is_better": scenario != "raw_design"}
            if scenario != "raw_design":
                scores[scenario]["gap_from_perfect_by_group"] = {
                    g: float(scenario_weights[g] * (1 - groups[g]["group_similarity"])) for g in GROUPS
                }
    report = {
        "query": query, "candidate": candidate, "fold": fold,
        "same_person_pair_excluded_from_ranking": re.search(r"person(\d+)_", Path(candidate).name).group(1) == person_match.group(1),
        "feature_source_matches_saved_evaluation_hashes": True,
        "support": support, "eligible_by_six_group_gate": eligible,
        "groups": groups, "scores": scores,
    }
    output.mkdir(parents=True, exist_ok=True)
    csv_path = output / "fields.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fields[0]))
        writer.writeheader()
        writer.writerows(fields)
    (output / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    def display(value: float | None, digits: int = 6) -> str:
        return f"{value:.{digits}f}" if value is not None else "—"

    markdown = [
        f"# {Path(query).name} vs {Path(candidate).name}", "",
        f"Fold {fold}; support = {support:.6f}; đủ sáu nhóm = {eligible}. "
        "Đây là phép tính cặp trực tiếp. Nếu cùng người, cặp này bị loại khỏi gallery xếp hạng trong đánh giá leave-person-out.", "",
        "Mỗi trường hợp lệ dùng Δz = (giá trị candidate − query) / std của gallery trong fold. "
        "Khoảng cách nhóm d = √[Σ(Δz²)/số trường dùng]. Cột `% d² nhóm` là tỷ trọng trong Σ(Δz²) "
        "của **nhóm đó**, không phải tỷ trọng trực tiếp trong điểm cuối. "
        "CSV đi kèm giữ số đầy đủ chính xác; bảng dưới đây làm tròn để đọc nhanh.", "",
        "| Nhóm | Trường dùng | d (RMS z) | m gallery | u=d/m | s=2^-u | w semantic | w(1-s) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    semantic_weights = weights["normalized_semantic"]
    for group in GROUPS:
        item = groups[group]
        gap = scores.get("normalized_semantic", {}).get("gap_from_perfect_by_group", {}).get(group)
        markdown.append(
            f"| {group.upper()} | {item['common_dimensions']}/{item['active_dimensions']} | "
            f"{display(item['distance_rms_z'])} | {display(item['gallery_pair_median'])} | "
            f"{display(item['normalized_distance'])} | {display(item['group_similarity'])} | "
            f"{semantic_weights[group]:.2f} | {display(gap)} |"
        )
    markdown += ["", "`w(1-s)` đo mức mỗi nhóm kéo điểm semantic xuống từ mốc hoàn toàn trùng (`S=1`).", "",
                 "| Cấu hình | Điểm | Hướng tốt |", "| --- | ---: | --- |"]
    for scenario, scored in scores.items():
        markdown.append(f"| {scenario} | {scored['score']:.9f} | {'cao hơn' if scored['higher_is_better'] else 'thấp hơn'} |")
    markdown += ["", "## Trường khác biệt nổi bật trong từng nhóm", "",
                 "| Nhóm | Trường | Δz | % d² nhóm |", "| --- | --- | ---: | ---: |"]
    for group in GROUPS:
        selected = sorted((item for item in fields if item["group"] == group.upper() and item["z_delta_squared"] is not None),
                          key=lambda item: item["z_delta_squared"], reverse=True)[:3]
        for row in selected:
            markdown.append(f"| {group.upper()} | `{row['field']}` | {row['z_delta']:.3f} | "
                            f"{100 * row['share_of_group_squared_distance']:.2f}% |")
    markdown += ["", "## Từng trường", ""]
    for group in GROUPS:
        markdown += [f"### Nhóm {group.upper()}", "",
                     "| # | Trường | Query | Candidate | Δ raw | abs Δ raw | std gallery | Δz | abs Δz | Δz² | % d² nhóm | Trạng thái |",
                     "| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
        for row in (item for item in fields if item["group"] == group.upper()):
            def number(value):
                return f"{value:.8g}" if value is not None else "—"
            share = f"{100 * row['share_of_group_squared_distance']:.2f}%" if row["share_of_group_squared_distance"] is not None else "—"
            markdown.append(
                f"| {row['index_1based']} | `{row['field']}` | {number(row['query_value'])} | "
                f"{number(row['candidate_value'])} | {number(row['raw_delta_candidate_minus_query'])} | "
                f"{number(row['absolute_raw_distance'])} | {number(row['gallery_std'])} | {number(row['z_delta'])} | "
                f"{number(row['absolute_z_distance'])} | {number(row['z_delta_squared'])} | {share} | {row['status']} |"
            )
        markdown.append("")
    (output / "field-by-field.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="Dataset-relative path as in the feature JSONL")
    parser.add_argument("candidate", help="Dataset-relative path as in the feature JSONL")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    output = args.output or (EVALUATION_ROOT / "pair-inspection" /
                             f"{Path(args.query).stem}__vs__{Path(args.candidate).stem}")
    report = inspect_pair(args.query, args.candidate, output)
    print(json.dumps({"output": str(output), "fold": report["fold"], "support": report["support"],
                      "eligible": report["eligible_by_six_group_gate"],
                      "groups": {g: report["groups"][g]["distance_rms_z"] for g in GROUPS},
                      "scores": {k: v["score"] for k, v in report["scores"].items()}}, indent=2))


if __name__ == "__main__":
    main()
