"""Regenerate a traceable A-F evidence pack for the written report.

The pack is deliberately separate from the full-dataset extraction outputs.  It
contains one normal case and one low-coverage case, the JSONL records, CLI logs,
diagnostic PNGs, and hashes of the source files that produced them.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
GROUPS = tuple("abcdef")
DIMENSIONS = {"a": 16, "b": 120, "c": 24, "d": 84, "e": 48, "f": 32}
PIPELINE_STEPS = (
    "decode MP4 to grayscale frames and validate KTH input",
    "segment the person and derive frame-wise boxes/masks",
    "derive motion observations required by the motion descriptors",
    "extract independent A-F descriptors with fixed dimensions",
    "record vector quality/validity instead of replacing missing data with observed zero",
    "render group-specific diagnostic images",
)
SOURCE_FILES = (
    Path("src/cbvr/preprocessing/video_reader.py"),
    Path("src/cbvr/preprocessing/person_region.py"),
    Path("src/cbvr/preprocessing/motion_flow.py"),
    Path("src/cbvr/features/combined.py"),
    *(Path(f"src/cbvr/features/feature_{group}.py") for group in GROUPS),
    *(Path(f"scripts/extract_feature_{group}.py") for group in GROUPS),
    Path("scripts/generate_intermediate_evidence.py"),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def run_group(group: str, case_name: str, video: Path, output: Path) -> dict:
    case_dir = output / case_name / f"feature-{group}"
    record_path = case_dir / "record.jsonl"
    log_path = case_dir / "extraction.log"
    visual_dir = case_dir / "visualizations"
    command = [
        sys.executable,
        str(ROOT / "scripts" / f"extract_feature_{group}.py"),
        str(video),
        "--output",
        str(record_path),
        "--log-file",
        str(log_path),
        "--visualization-dir",
        str(visual_dir),
        "--max-visualizations",
        "1",
    ]
    environment = os.environ.copy()
    source_root = str(ROOT / "src")
    environment["PYTHONPATH"] = source_root + (
        os.pathsep + environment["PYTHONPATH"]
        if environment.get("PYTHONPATH")
        else ""
    )
    completed = subprocess.run(
        command,
        cwd=ROOT,
        env=environment,
        check=True,
        text=True,
        capture_output=True,
    )
    images = sorted(visual_dir.rglob("*.png"))
    if len(images) != 1:
        raise RuntimeError(
            f"Expected one diagnostic PNG for {case_name}/{group}, got {len(images)}"
        )
    record = json.loads(record_path.read_text(encoding="utf-8").strip())
    vector = record.get("vector", [])
    if len(vector) != DIMENSIONS[group]:
        raise RuntimeError(
            f"Feature {group.upper()} has {len(vector)} values, expected {DIMENSIONS[group]}"
        )
    return {
        "group": group.upper(),
        "dimension": DIMENSIONS[group],
        "record": relative(record_path),
        "log": relative(log_path),
        "visualization": relative(images[0]),
        "quality": record.get("quality", {}),
        "elapsed_seconds": record.get("elapsed_seconds"),
        "command": [relative(Path(item)) if index in (0, 1, 2) else item
                    for index, item in enumerate(command)],
    }


def write_pipeline_log(output: Path, generated_at: str, cases: dict[str, Path], results: dict) -> None:
    lines = [f"generated_at={generated_at}", "pipeline_steps:"]
    lines.extend(f"  {index}. {step}" for index, step in enumerate(PIPELINE_STEPS, 1))
    for case_name, video in cases.items():
        lines.append(f"case={case_name} video={relative(video)}")
        for item in results[case_name]:
            lines.append(
                "  group={group} dimension={dimension} elapsed={elapsed:.6f}s "
                "quality={quality} visual={visual}".format(
                    group=item["group"],
                    dimension=item["dimension"],
                    elapsed=item["elapsed_seconds"],
                    quality=json.dumps(item["quality"], ensure_ascii=False, sort_keys=True),
                    visual=item["visualization"],
                )
            )
    (output / "pipeline.log").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_readme(output: Path, cases: dict[str, Path]) -> None:
    lines = [
        "# Bộ minh chứng trung gian A-F",
        "",
        "Bộ này được tạo tự động bằng code hiện tại. `manifest.json` ghi thời điểm,",
        "SHA-256 mã nguồn, lệnh chạy, chất lượng và đường dẫn của từng sản phẩm.",
        "",
        "## Hai ca kiểm chứng",
        "",
    ]
    for name, video in cases.items():
        meaning = "ca trích rút bình thường" if name == "success" else "ca thiếu dữ liệu hợp lệ"
        lines.append(f"- `{name}`: `{relative(video)}` — {meaning}.")
    lines.extend([
        "",
        "## Đọc sản phẩm theo trình tự",
        "",
        "1. `extraction.log`: video đầu vào, số frame/cặp hợp lệ và thời gian.",
        "2. `record.jsonl`: vector, validity/quality và số chiều thực tế.",
        "3. `visualizations/**/*.png`: ảnh/đồ thị giải thích phép đo của nhóm A-F.",
        "4. `pipeline.log`: thứ tự sáu bước và quality của A-F trên hai ca kiểm chứng.",
        "5. `manifest.json`: nối tất cả sản phẩm với đúng phiên bản code bằng SHA-256.",
        "",
        "Các file trong `outputs/` bị Git bỏ qua vì là sản phẩm có thể tái sinh.",
        "Chạy lại lệnh sau sau mỗi lần đổi tiền xử lý hoặc công thức A-F:",
        "",
        "```powershell",
        "$env:PYTHONPATH = \"src\"",
        "python scripts/generate_intermediate_evidence.py",
        "```",
        "",
    ])
    (output / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/intermediate-results/report-pack-current"),
    )
    parser.add_argument(
        "--success",
        type=Path,
        default=Path("data/raw/boxing/person01_boxing_d1.mp4"),
    )
    parser.add_argument(
        "--low-coverage",
        type=Path,
        default=Path("data/raw/boxing/person16_boxing_d2.mp4"),
    )
    arguments = parser.parse_args()
    output = (ROOT / arguments.output).resolve() if not arguments.output.is_absolute() else arguments.output
    cases = {
        "success": (ROOT / arguments.success).resolve() if not arguments.success.is_absolute() else arguments.success,
        "low-coverage": (ROOT / arguments.low_coverage).resolve()
        if not arguments.low_coverage.is_absolute()
        else arguments.low_coverage,
    }
    for name, video in cases.items():
        if not video.is_file():
            parser.error(f"{name} video not found: {video}")

    output.mkdir(parents=True, exist_ok=True)
    results = {
        name: [run_group(group, name, video, output) for group in GROUPS]
        for name, video in cases.items()
    }
    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    manifest = {
        "schema_version": 1,
        "generated_at": generated_at,
        "purpose": "Reproducible intermediate evidence for the CBVR report",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "pipeline_steps": list(PIPELINE_STEPS),
        "dimensions": {key.upper(): value for key, value in DIMENSIONS.items()},
        "cases": {name: relative(video) for name, video in cases.items()},
        "source_sha256": {
            path.as_posix(): sha256(ROOT / path) for path in SOURCE_FILES
        },
        "results": results,
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_pipeline_log(output, generated_at, cases, results)
    write_readme(output, cases)
    print(json.dumps({
        "output": relative(output),
        "cases": list(cases),
        "groups_per_case": len(GROUPS),
        "diagnostic_images": sum(len(items) for items in results.values()),
        "manifest": relative(output / "manifest.json"),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
