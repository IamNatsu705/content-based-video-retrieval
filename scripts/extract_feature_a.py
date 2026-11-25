"""Extract feature group A from one video or a directory of MP4 videos."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from cbvr.features.feature_a import (
    FeatureADiagnostics,
    extract_feature_a_from_path,
)


LOGGER = logging.getLogger("extract_feature_a")


def _video_paths(input_path: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    if input_path.is_dir():
        return sorted(input_path.rglob("*.mp4"))
    raise FileNotFoundError(f"Input not found: {input_path}")


def _render_contact_sheet(
    frames: np.ndarray,
    diagnostics: FeatureADiagnostics,
    output_path: Path,
    sample_count: int = 8,
) -> None:
    indices = np.linspace(0, frames.shape[0] - 1, sample_count, dtype=int)
    rendered: list[np.ndarray] = []
    for index in indices:
        canvas = cv2.cvtColor(frames[index], cv2.COLOR_GRAY2BGR)
        mask = diagnostics.regions.masks[index]
        overlay = canvas.copy()
        overlay[mask] = (30, 170, 30)
        canvas = cv2.addWeighted(canvas, 0.7, overlay, 0.3, 0)
        if diagnostics.regions.valid[index]:
            x, y, width, height = diagnostics.regions.boxes[index]
            cv2.rectangle(
                canvas,
                (int(x), int(y)),
                (int(x + width - 1), int(y + height - 1)),
                (255, 100, 0),
                1,
            )
            if index < diagnostics.a_vectors.shape[0] and diagnostics.motion_valid[index]:
                center = (int(x + width / 2), int(y + height / 2))
                relative_pixels = diagnostics.a_vectors[index] * max(int(height), 12)
                tip = (
                    int(round(center[0] + 5.0 * relative_pixels[0])),
                    int(round(center[1] + 5.0 * relative_pixels[1])),
                )
                cv2.arrowedLine(canvas, center, tip, (0, 0, 255), 2, tipLength=0.25)
        cv2.putText(
            canvas,
            f"t={index} valid={int(diagnostics.regions.valid[index])}",
            (3, 12),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.32,
            (0, 255, 255),
            1,
            cv2.LINE_AA,
        )
        rendered.append(canvas)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output_path), np.concatenate(rendered, axis=1)):
        raise OSError(f"Cannot write visualization: {output_path}")


def _configure_logging(log_file: Path | None) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8", mode="w"))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=handlers,
        force=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="MP4 file or dataset directory")
    parser.add_argument("--output", type=Path, required=True, help="Output JSONL file")
    parser.add_argument("--log-file", type=Path)
    parser.add_argument("--visualization-dir", type=Path)
    parser.add_argument("--max-visualizations", type=int, default=6)
    parser.add_argument("--limit", type=int)
    arguments = parser.parse_args()
    _configure_logging(arguments.log_file)

    paths = _video_paths(arguments.input)
    if arguments.limit is not None:
        paths = paths[: arguments.limit]
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    LOGGER.info("start input=%s videos=%d output=%s", arguments.input, len(paths), arguments.output)

    completed = 0
    failed = 0
    visualized_directories: set[str] = set()
    started_all = perf_counter()
    with arguments.output.open("w", encoding="utf-8") as output_file:
        for video_path in paths:
            started = perf_counter()
            try:
                result, diagnostics, video = extract_feature_a_from_path(video_path)
                elapsed = perf_counter() - started
                record = {
                    "path": video_path.as_posix(),
                    "input": {
                        "frame_count": video.frame_count,
                        "pair_count": video.pair_count,
                        "height": int(video.frames.shape[1]),
                        "width": int(video.frames.shape[2]),
                        "fps": video.fps,
                    },
                    **result.to_dict(),
                    "elapsed_seconds": elapsed,
                }
                output_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                completed += 1
                LOGGER.info(
                    "ok path=%s frames=%d valid_motion=%d/%d elapsed=%.3fs",
                    video_path,
                    video.frame_count,
                    result.quality.valid_motion_pairs,
                    result.quality.pair_count,
                    elapsed,
                )
                directory_key = video_path.parent.as_posix()
                if (
                    arguments.visualization_dir is not None
                    and directory_key not in visualized_directories
                    and len(visualized_directories) < arguments.max_visualizations
                ):
                    visualization_path = (
                        arguments.visualization_dir
                        / video_path.parent.name
                        / f"{video_path.stem}.png"
                    )
                    _render_contact_sheet(
                        video.frames,
                        diagnostics,
                        visualization_path,
                    )
                    visualized_directories.add(directory_key)
            except Exception:
                failed += 1
                LOGGER.exception("failed path=%s", video_path)

    elapsed_all = perf_counter() - started_all
    LOGGER.info(
        "done completed=%d failed=%d elapsed=%.3fs mean=%.3fs/video",
        completed,
        failed,
        elapsed_all,
        elapsed_all / max(completed + failed, 1),
    )
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
