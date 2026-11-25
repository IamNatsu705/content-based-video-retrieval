"""Extract feature group E from one video or a directory of MP4 videos."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import logging
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from cbvr.features.feature_e import (
    GRAY_GRID_COLUMNS,
    GRAY_GRID_ROWS,
    HISTOGRAM_BINS,
    NORMALIZED_SIZE,
    PROJECTION_BANDS,
    FeatureEDiagnostics,
    extract_feature_e_from_path,
)


LOGGER = logging.getLogger("extract_feature_e")


def _video_paths(input_path: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    if input_path.is_dir():
        return sorted(input_path.rglob("*.mp4"))
    raise FileNotFoundError(f"Input not found: {input_path}")


def _render_diagnostic(
    frames: np.ndarray,
    diagnostics: FeatureEDiagnostics,
    output_path: Path,
    sample_count: int = 8,
) -> None:
    """Vẽ frame gốc, người 32×32, hai hệ lưới và histogram trung bình."""

    indices = np.linspace(0, frames.shape[0] - 1, sample_count, dtype=int)
    tile_width = 160
    original_height = 120
    normalized_scale = 4
    normalized_display_size = NORMALIZED_SIZE * normalized_scale
    tile_height = original_height + normalized_display_size + 26
    tiles: list[np.ndarray] = []

    for index in indices:
        original = cv2.cvtColor(frames[index], cv2.COLOR_GRAY2BGR)
        original = cv2.resize(original, (tile_width, original_height))
        source_height, source_width = frames[index].shape
        if diagnostics.regions.valid[index]:
            mask = cv2.resize(
                diagnostics.regions.masks[index].astype(np.uint8),
                (tile_width, original_height),
                interpolation=cv2.INTER_NEAREST,
            ).astype(bool)
            overlay = original.copy()
            overlay[mask] = (30, 180, 30)
            original = cv2.addWeighted(original, 0.7, overlay, 0.3, 0)
            x, y, width, height = diagnostics.regions.boxes[index]
            p0 = (
                int(round(x * tile_width / source_width)),
                int(round(y * original_height / source_height)),
            )
            p1 = (
                int(round((x + width) * tile_width / source_width)),
                int(round((y + height) * original_height / source_height)),
            )
            cv2.rectangle(original, p0, p1, (255, 100, 0), 1)

        tile = np.full((tile_height, tile_width, 3), 22, dtype=np.uint8)
        tile[:original_height] = original
        left = (tile_width - normalized_display_size) // 2
        top = original_height + 17
        if diagnostics.frame_valid[index]:
            person = cv2.resize(
                diagnostics.normalized_images[index],
                (normalized_display_size, normalized_display_size),
                interpolation=cv2.INTER_NEAREST,
            )
            person_bgr = cv2.cvtColor(person, cv2.COLOR_GRAY2BGR)
            person_mask = cv2.resize(
                diagnostics.normalized_masks[index].astype(np.uint8),
                (normalized_display_size, normalized_display_size),
                interpolation=cv2.INTER_NEAREST,
            ).astype(bool)
            green = person_bgr.copy()
            green[person_mask] = (20, 150, 20)
            person_bgr = cv2.addWeighted(person_bgr, 0.78, green, 0.22, 0)
            tile[top : top + normalized_display_size, left : left + normalized_display_size] = person_bgr

            for band in range(1, PROJECTION_BANDS):
                y_line = top + band * normalized_display_size // PROJECTION_BANDS
                cv2.line(
                    tile,
                    (left, y_line),
                    (left + normalized_display_size - 1, y_line),
                    (0, 210, 255),
                    1,
                )
            for row in range(1, GRAY_GRID_ROWS):
                y_line = top + row * normalized_display_size // GRAY_GRID_ROWS
                cv2.line(
                    tile,
                    (left, y_line),
                    (left + normalized_display_size - 1, y_line),
                    (255, 210, 0),
                    1,
                )
            for column in range(1, GRAY_GRID_COLUMNS):
                x_line = left + column * normalized_display_size // GRAY_GRID_COLUMNS
                cv2.line(
                    tile,
                    (x_line, top),
                    (x_line, top + normalized_display_size - 1),
                    (255, 210, 0),
                    1,
                )
        else:
            cv2.putText(
                tile,
                "no valid person",
                (left + 9, top + 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.38,
                (80, 80, 255),
                1,
                cv2.LINE_AA,
            )

        cv2.putText(
            tile,
            f"t={index} valid={int(diagnostics.frame_valid[index])}",
            (3, 13),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.36,
            (0, 255, 255),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            tile,
            "projection=yellow grid=cyan",
            (3, original_height + 12),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.31,
            (210, 210, 210),
            1,
            cv2.LINE_AA,
        )
        tiles.append(tile)

    contact = np.concatenate(tiles, axis=1)
    chart_height = 178
    chart = np.full((chart_height, contact.shape[1], 3), 26, dtype=np.uint8)
    valid_histograms = diagnostics.histogram_values[diagnostics.frame_valid]
    histogram = (
        np.mean(valid_histograms, axis=0)
        if valid_histograms.size
        else np.zeros(HISTOGRAM_BINS)
    )
    left_margin = 55
    right_margin = 20
    baseline = chart_height - 28
    usable_width = chart.shape[1] - left_margin - right_margin
    bar_width = usable_width / HISTOGRAM_BINS
    maximum = max(float(np.max(histogram)), 1e-12)
    for index, value in enumerate(histogram):
        x0 = int(round(left_margin + index * bar_width + 2))
        x1 = int(round(left_margin + (index + 1) * bar_width - 2))
        y0 = int(round(baseline - 112 * float(value) / maximum))
        cv2.rectangle(chart, (x0, y0), (x1, baseline), (180, 130, 45), -1)
        cv2.putText(
            chart,
            str(index),
            (x0, baseline + 16),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.34,
            (205, 205, 205),
            1,
            cv2.LINE_AA,
        )
    cv2.putText(
        chart,
        "mean normalized grayscale histogram (16 bins, person pixels only)",
        (left_margin, 17),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (235, 235, 235),
        1,
        cv2.LINE_AA,
    )
    cv2.line(chart, (left_margin, baseline), (chart.shape[1] - right_margin, baseline), (180, 180, 180), 1)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output_path), np.concatenate((contact, chart), axis=0)):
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
    result, _, video = extract_feature_e_from_path(video_path)
    return _record_from_result(video_path, result, video, perf_counter() - started)


def _log_success(video_path: Path, record: dict) -> None:
    quality = record["quality"]
    LOGGER.info(
        "ok path=%s frames=%d normalized=%d/%d mask_area=%.4f histogram=%s elapsed=%.3fs",
        video_path,
        record["input"]["frame_count"],
        quality["normalized_frame_count"],
        quality["frame_count"],
        quality["mean_normalized_mask_area_ratio"],
        quality["histogram_statistics_valid"],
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
                    result, diagnostics, video = extract_feature_e_from_path(video_path)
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
