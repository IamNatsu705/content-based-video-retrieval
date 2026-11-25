"""Extract feature group F from one video or a directory of MP4 videos."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import logging
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from cbvr.features.feature_f import (
    CELL_COUNT,
    CHANGE_THRESHOLD,
    GRID_COLUMNS,
    GRID_ROWS,
    FeatureFDiagnostics,
    extract_feature_f_from_path,
    feature_f_cell_intersections,
)


LOGGER = logging.getLogger("extract_feature_f")


def _video_paths(input_path: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    if input_path.is_dir():
        return sorted(input_path.rglob("*.mp4"))
    raise FileNotFoundError(f"Input not found: {input_path}")


def _heat_color(value: float, maximum: float) -> tuple[int, int, int]:
    normalized = np.uint8(np.clip(value / max(maximum, 1e-12), 0.0, 1.0) * 255)
    color = cv2.applyColorMap(np.array([[normalized]], dtype=np.uint8), cv2.COLORMAP_TURBO)
    return tuple(int(channel) for channel in color[0, 0])


def _render_heatmap(
    canvas: np.ndarray,
    values: np.ndarray,
    *,
    left: int,
    top: int,
    title: str,
) -> None:
    cell_size = 48
    maximum = max(float(np.max(values)), 1e-12)
    cv2.putText(
        canvas,
        title,
        (left, top - 12),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (235, 235, 235),
        1,
        cv2.LINE_AA,
    )
    for row in range(GRID_ROWS):
        for column in range(GRID_COLUMNS):
            cell = row * GRID_COLUMNS + column
            x0 = left + column * cell_size
            y0 = top + row * cell_size
            color = _heat_color(float(values[cell]), maximum)
            cv2.rectangle(
                canvas,
                (x0, y0),
                (x0 + cell_size - 1, y0 + cell_size - 1),
                color,
                -1,
            )
            cv2.rectangle(
                canvas,
                (x0, y0),
                (x0 + cell_size - 1, y0 + cell_size - 1),
                (230, 230, 230),
                1,
            )
            cv2.putText(
                canvas,
                f"{values[cell]:.3f}",
                (x0 + 4, y0 + 27),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.34,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )


def _render_diagnostic(
    frames: np.ndarray,
    diagnostics: FeatureFDiagnostics,
    output_path: Path,
    sample_count: int = 8,
) -> None:
    """Vẽ pixel đổi màu trong lưới F cùng heatmap mean/std 16 ô."""

    pair_count = diagnostics.pair_valid.size
    indices = np.linspace(0, pair_count - 1, sample_count, dtype=int)
    thumbnails: list[np.ndarray] = []
    for index in indices:
        canvas = cv2.cvtColor(frames[index], cv2.COLOR_GRAY2BGR)
        if diagnostics.regions.valid[index]:
            mask = diagnostics.regions.masks[index]
            green = canvas.copy()
            green[mask] = (25, 150, 25)
            canvas = cv2.addWeighted(canvas, 0.8, green, 0.2, 0)
            x, y, width, height = diagnostics.regions.boxes[index]
            cv2.rectangle(
                canvas,
                (int(x), int(y)),
                (int(x + width - 1), int(y + height - 1)),
                (255, 100, 0),
                1,
            )
        if diagnostics.pair_valid[index]:
            bounds, valid, _ = feature_f_cell_intersections(
                diagnostics.regions.boxes[index], frames[index].shape
            )
            difference = cv2.absdiff(frames[index], frames[index + 1])
            changed = difference > CHANGE_THRESHOLD
            red_overlay = canvas.copy()
            for cell in np.flatnonzero(valid):
                x0, y0, x1, y1 = bounds[cell]
                local_changed = changed[y0:y1, x0:x1]
                view = red_overlay[y0:y1, x0:x1]
                view[local_changed] = (0, 0, 255)
                ratio = float(diagnostics.cell_change_ratios[index, cell])
                color = _heat_color(ratio, 1.0)
                cv2.rectangle(canvas, (x0, y0), (x1 - 1, y1 - 1), color, 1)
            canvas = cv2.addWeighted(canvas, 0.7, red_overlay, 0.3, 0)

        cv2.putText(
            canvas,
            f"pair={index} valid={int(diagnostics.pair_valid[index])}",
            (3, 12),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.32,
            (0, 255, 255),
            1,
            cv2.LINE_AA,
        )
        thumbnails.append(canvas)
    contact = np.concatenate(thumbnails, axis=1)

    valid_counts = np.count_nonzero(diagnostics.cell_valid, axis=0)
    means = np.zeros(CELL_COUNT, dtype=np.float32)
    deviations = np.zeros(CELL_COUNT, dtype=np.float32)
    for cell in range(CELL_COUNT):
        flags = diagnostics.cell_valid[:, cell]
        if valid_counts[cell]:
            observations = diagnostics.cell_change_ratios[flags, cell]
            means[cell] = np.mean(observations)
            deviations[cell] = np.std(observations, ddof=0)

    panel_height = 260
    panel = np.full((panel_height, contact.shape[1], 3), 24, dtype=np.uint8)
    first_left = 90
    second_left = 430
    _render_heatmap(panel, means, left=first_left, top=48, title="mean changed-pixel ratio")
    _render_heatmap(
        panel,
        deviations,
        left=second_left,
        top=48,
        title="std changed-pixel ratio",
    )
    cv2.putText(
        panel,
        "red pixels: |I(t+1)-I(t)| > 12; blue box: person; colored borders: F cells",
        (700, 95),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.43,
        (220, 220, 220),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        panel,
        "grid is divided geometrically before clipping at image boundaries",
        (700, 123),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.43,
        (220, 220, 220),
        1,
        cv2.LINE_AA,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output_path), np.concatenate((contact, panel), axis=0)):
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


def _record_from_result(video_path: Path, result, video, elapsed: float) -> dict:
    return {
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


def _extract_record(video_path: Path) -> dict:
    cv2.setNumThreads(1)
    started = perf_counter()
    result, _, video = extract_feature_f_from_path(video_path)
    return _record_from_result(video_path, result, video, perf_counter() - started)


def _log_success(video_path: Path, record: dict) -> None:
    quality = record["quality"]
    valid_cells = sum(bool(value) for value in quality["cell_statistics_valid"])
    LOGGER.info(
        "ok path=%s frames=%d valid_f=%d/%d cells=%d/16 small_height=%d elapsed=%.3fs",
        video_path,
        record["input"]["frame_count"],
        quality["valid_feature_pairs"],
        quality["pair_count"],
        valid_cells,
        quality["small_height_pair_count"],
        record["elapsed_seconds"],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="MP4 file or dataset directory")
    parser.add_argument("--output", type=Path, required=True, help="Output JSONL file")
    parser.add_argument("--log-file", type=Path)
    parser.add_argument("--visualization-dir", type=Path)
    parser.add_argument("--max-visualizations", type=int, default=6)
    parser.add_argument("--limit", type=int)
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Parallel extraction processes; visualization requires 1 worker",
    )
    arguments = parser.parse_args()
    _configure_logging(arguments.log_file)

    if arguments.workers < 1:
        parser.error("--workers must be at least 1")
    if arguments.visualization_dir is not None and arguments.workers != 1:
        parser.error("--visualization-dir requires --workers 1")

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
        if arguments.workers > 1:
            with ProcessPoolExecutor(max_workers=arguments.workers) as executor:
                futures = [executor.submit(_extract_record, path) for path in paths]
                for video_path, future in zip(paths, futures, strict=True):
                    try:
                        record = future.result()
                        output_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                        output_file.flush()
                        completed += 1
                        _log_success(video_path, record)
                    except Exception:
                        failed += 1
                        LOGGER.exception("failed path=%s", video_path)
        else:
            for video_path in paths:
                started = perf_counter()
                try:
                    result, diagnostics, video = extract_feature_f_from_path(video_path)
                    record = _record_from_result(video_path, result, video, perf_counter() - started)
                    output_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                    output_file.flush()
                    completed += 1
                    _log_success(video_path, record)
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
                        _render_diagnostic(video.frames, diagnostics, visualization_path)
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
