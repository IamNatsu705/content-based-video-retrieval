"""Extract feature group D from one video or a directory of MP4 videos."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import logging
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from cbvr.features.feature_d import (
    FIXED_LAGS,
    GRID_ROWS,
    SEGMENT_COUNT,
    FeatureDDiagnostics,
    extract_feature_d_from_path,
)


LOGGER = logging.getLogger("extract_feature_d")


def _video_paths(input_path: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    if input_path.is_dir():
        return sorted(input_path.rglob("*.mp4"))
    raise FileNotFoundError(f"Input not found: {input_path}")


def _render_temporal_diagnostic(
    frames: np.ndarray,
    diagnostics: FeatureDDiagnostics,
    output_path: Path,
    sample_count: int = 8,
) -> None:
    indices = np.linspace(0, frames.shape[0] - 1, sample_count, dtype=int)
    thumbnails: list[np.ndarray] = []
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
            for row in range(1, GRID_ROWS):
                grid_y = int(round(y + row * height / GRID_ROWS))
                cv2.line(
                    canvas,
                    (int(x), grid_y),
                    (int(x + width), grid_y),
                    (0, 220, 220),
                    1,
                )
        pair_valid = index < diagnostics.pair_valid.size and diagnostics.pair_valid[index]
        cv2.putText(
            canvas,
            f"t={index} valid={int(pair_valid)}",
            (3, 12),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.32,
            (0, 255, 255),
            1,
            cv2.LINE_AA,
        )
        thumbnails.append(canvas)
    contact_sheet = np.concatenate(thumbnails, axis=1)

    pair_count = diagnostics.row_activity.shape[0]
    plot_width = max(800, int(contact_sheet.shape[1]))
    if contact_sheet.shape[1] != plot_width:
        contact_sheet = cv2.resize(
            contact_sheet,
            (plot_width, contact_sheet.shape[0]),
            interpolation=cv2.INTER_AREA,
        )
    panel_height = 78
    left_margin = 42
    right_margin = 12
    chart = np.full((GRID_ROWS * panel_height, plot_width, 3), 24, dtype=np.uint8)

    def time_x(index: int) -> int:
        if pair_count <= 1:
            return left_margin
        return int(round(left_margin + index * (plot_width - left_margin - right_margin) / (pair_count - 1)))

    split_indices = np.array_split(np.arange(pair_count), SEGMENT_COUNT)
    segment_colors = ((30, 30, 38), (38, 32, 30), (30, 38, 32), (38, 30, 38))
    for row in range(GRID_ROWS):
        top = row * panel_height
        bottom = top + panel_height - 1
        for segment, positions in enumerate(split_indices):
            if positions.size == 0:
                continue
            x0 = time_x(int(positions[0]))
            x1 = time_x(int(positions[-1]))
            cv2.rectangle(chart, (x0, top), (x1, bottom), segment_colors[segment], -1)
        start = int(diagnostics.longest_segment_start[row])
        stop = int(diagnostics.longest_segment_stop[row])
        if stop > start:
            cv2.rectangle(
                chart,
                (time_x(start), top + 1),
                (time_x(stop - 1), bottom - 1),
                (150, 150, 150),
                1,
            )

        valid = diagnostics.row_valid[:, row]
        values = diagnostics.row_activity[:, row]
        observed = values[valid]
        minimum = float(np.min(observed)) if observed.size else 0.0
        maximum = float(np.max(observed)) if observed.size else 0.0
        span = maximum - minimum

        def value_y(value: float) -> int:
            if span <= 1e-12:
                return top + panel_height // 2
            fraction = (value - minimum) / span
            return int(round(bottom - 12 - fraction * (panel_height - 27)))

        previous_index: int | None = None
        for index in range(pair_count):
            if not valid[index]:
                cv2.line(
                    chart,
                    (time_x(index), bottom - 4),
                    (time_x(index), bottom - 1),
                    (0, 0, 180),
                    1,
                )
                previous_index = None
                continue
            point = (time_x(index), value_y(float(values[index])))
            if previous_index is not None and index == previous_index + 1:
                previous = (
                    time_x(previous_index),
                    value_y(float(values[previous_index])),
                )
                cv2.line(chart, previous, point, (255, 190, 40), 1, cv2.LINE_AA)
            cv2.circle(chart, point, 1, (255, 220, 80), -1)
            previous_index = index

        peak_text = (
            f"peak={int(diagnostics.peak_lag_frames[row])} "
            f"r={float(diagnostics.peak_correlations[row]):.2f}"
            if diagnostics.peak_valid[row]
            else "peak=missing"
        )
        valid_lags = int(np.count_nonzero(diagnostics.fixed_lag_valid[row]))
        cv2.putText(
            chart,
            f"r{row} [{minimum:.4f},{maximum:.4f}] fixed={valid_lags}/{len(FIXED_LAGS)} {peak_text}",
            (3, top + 12),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.34,
            (225, 225, 225),
            1,
            cv2.LINE_AA,
        )
        cv2.line(chart, (0, bottom), (plot_width - 1, bottom), (65, 65, 65), 1)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    image = np.concatenate((contact_sheet, chart), axis=0)
    if not cv2.imwrite(str(output_path), image):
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
    result, _, video = extract_feature_d_from_path(video_path)
    elapsed = perf_counter() - started
    return _record_from_result(video_path, result, video, elapsed)


def _log_success(video_path: Path, record: dict) -> None:
    quality = record["quality"]
    fixed_valid = sum(sum(bool(value) for value in row) for row in quality["fixed_lag_valid"])
    peaks = sum(bool(value) for value in quality["peak_valid"])
    LOGGER.info(
        "ok path=%s frames=%d valid_motion=%d/%d fixed_lags=%d/48 peaks=%d/6 elapsed=%.3fs",
        video_path,
        record["input"]["frame_count"],
        quality["valid_motion_pairs"],
        quality["pair_count"],
        fixed_valid,
        peaks,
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
                    result, diagnostics, video = extract_feature_d_from_path(video_path)
                    elapsed = perf_counter() - started
                    record = _record_from_result(video_path, result, video, elapsed)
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
                        _render_temporal_diagnostic(video.frames, diagnostics, visualization_path)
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
