"""Validate and compare two complete A-F JSONL export roots."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path


FILES = {
    "a": ("all-videos.jsonl", 16),
    "b": ("all-videos.jsonl", 120),
    "c": ("all-videos.jsonl", 24),
    "d": ("all-videos.jsonl", 84),
    "e": ("all.jsonl", 48),
    "f": ("all.jsonl", 32),
}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_group(root: Path, group: str, filename: str, dimension: int) -> tuple[Path, dict]:
    path = root / f"feature-{group}" / filename
    records = {}
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            record = json.loads(line)
            video = record["path"].replace("\\", "/")
            if video in records:
                raise ValueError(f"Duplicate path in {path}:{line_number}: {video}")
            if record["group"].lower() != group or record["dimension"] != dimension:
                raise ValueError(f"Wrong group/dimension in {path}:{line_number}")
            vector = record["vector"]
            if len(vector) != dimension or not all(math.isfinite(value) for value in vector):
                raise ValueError(f"Invalid vector in {path}:{line_number}")
            if len(record["named_values"]) != dimension:
                raise ValueError(f"Wrong named_values length in {path}:{line_number}")
            records[video] = record
    if len(records) != 599:
        raise ValueError(f"Expected 599 records in {path}, got {len(records)}")
    return path, records


def compare_group(old_root: Path, new_root: Path, group: str, filename: str, dimension: int) -> dict:
    old_path, old = load_group(old_root, group, filename, dimension)
    new_path, new = load_group(new_root, group, filename, dimension)
    if old.keys() != new.keys():
        missing = sorted(old.keys() - new.keys())
        added = sorted(new.keys() - old.keys())
        raise ValueError(f"Path mismatch for {group}: missing={missing[:5]} added={added[:5]}")

    vector_exact = named_exact = quality_exact = input_exact = semantic_exact = 0
    max_absolute_difference = 0.0
    changed_examples = []
    old_elapsed = new_elapsed = 0.0
    for video in old:
        before, after = old[video], new[video]
        vector_equal = before["vector"] == after["vector"]
        named_equal = before["named_values"] == after["named_values"]
        quality_equal = before["quality"] == after["quality"]
        input_equal = before["input"] == after["input"]
        vector_exact += vector_equal
        named_exact += named_equal
        quality_exact += quality_equal
        input_exact += input_equal
        semantic_equal = vector_equal and named_equal and quality_equal and input_equal
        semantic_exact += semantic_equal
        if not semantic_equal and len(changed_examples) < 10:
            changed_examples.append(video)
        max_absolute_difference = max(
            max_absolute_difference,
            max(abs(left - right) for left, right in zip(before["vector"], after["vector"], strict=True)),
        )
        old_elapsed += float(before.get("elapsed_seconds", 0.0))
        new_elapsed += float(after.get("elapsed_seconds", 0.0))

    return {
        "group": group.upper(),
        "dimension": dimension,
        "records": len(new),
        "finite_vectors": len(new),
        "unique_paths": len(new),
        "vector_exact_records": vector_exact,
        "named_values_exact_records": named_exact,
        "quality_exact_records": quality_exact,
        "input_exact_records": input_exact,
        "semantic_exact_records": semantic_exact,
        "max_absolute_vector_difference": max_absolute_difference,
        "changed_examples": changed_examples,
        "old_elapsed_seconds_sum": old_elapsed,
        "new_elapsed_seconds_sum": new_elapsed,
        "old_sha256": file_sha256(old_path),
        "new_sha256": file_sha256(new_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old_root", type=Path)
    parser.add_argument("new_root", type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    groups = [
        compare_group(arguments.old_root, arguments.new_root, group, filename, dimension)
        for group, (filename, dimension) in FILES.items()
    ]
    report = {
        "old_root": arguments.old_root.as_posix(),
        "new_root": arguments.new_root.as_posix(),
        "expected_records_per_group": 599,
        "groups": groups,
        "all_semantically_exact": all(item["semantic_exact_records"] == 599 for item in groups),
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if arguments.output:
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        arguments.output.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
