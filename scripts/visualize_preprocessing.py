"""Render grayscale, person regions or optical flow using the existing pipeline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cbvr.preprocessing.motion_flow import FarnebackConfig, calculate_dense_flow
from cbvr.preprocessing.person_region import estimate_person_regions
from cbvr.preprocessing.query_video import load_query_video
from cbvr.preprocessing.video_reader import load_gray_video


def render_video(path: Path, frames, fps: float, count: int) -> dict:
    """Write an annotated MP4 and a six-sample PNG, with even-sized padding."""
    writer = None
    samples = []
    selected = set(np.unique(np.linspace(0, count - 1, 6, dtype=int)).tolist())
    written = 0
    try:
        for index, frame in enumerate(frames):
            height, width = frame.shape[:2]
            # MPEG-4 requires even dimensions. Padding is for display only.
            frame = cv2.copyMakeBorder(frame, 0, height % 2, 0, width % 2,
                                       cv2.BORDER_CONSTANT, value=(0, 0, 0))
            if writer is None:
                size = (frame.shape[1], frame.shape[0])
                writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"),
                                         fps, size)
                if not writer.isOpened():
                    raise OSError(f"Cannot create MP4: {path}")
            writer.write(frame)
            if index in selected:
                canvas = cv2.resize(frame, None, fx=3, fy=3,
                                    interpolation=cv2.INTER_NEAREST)
                cv2.rectangle(canvas, (0, 0), (canvas.shape[1], 25), (0, 0, 0), -1)
                cv2.putText(canvas, f"index={index} time={index / fps:.2f}s",
                            (5, 18), cv2.FONT_HERSHEY_SIMPLEX, .45,
                            (255, 255, 255), 1, cv2.LINE_AA)
                samples.append(canvas)
            written += 1
    finally:
        if writer is not None:
            writer.release()
    if written != count:
        raise ValueError(f"Expected {count} output frames, wrote {written}")
    sheet = path.with_suffix(".png")
    if not cv2.imwrite(str(sheet), np.concatenate(samples, axis=1)):
        raise OSError(f"Cannot write PNG: {sheet}")
    return {"video": str(path), "samples": str(sheet), "frame_count": written,
            "fps": fps, "duration_seconds": written / fps, "size": list(size)}


def region_frames(video, regions):
    for index, gray in enumerate(video.frames):
        canvas = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        if regions.valid[index]:
            mask = regions.masks[index]
            canvas[mask] = (.55 * canvas[mask] + .45 * np.array([40, 210, 40])).astype(np.uint8)
            x, y, width, height = map(int, regions.boxes[index])
            cv2.rectangle(canvas, (x, y), (x + width - 1, y + height - 1),
                          (0, 220, 255), 1)
        else:
            cv2.putText(canvas, "INVALID REGION", (3, 12), cv2.FONT_HERSHEY_SIMPLEX,
                        .3, (0, 0, 255), 1, cv2.LINE_AA)
        yield canvas


def flow_frames(video, display_limit: float):
    """Left: raw-flow arrows x4. Right: direction hue, fixed magnitude scale."""
    config = FarnebackConfig()
    for _, previous, current in video.frame_pairs():
        flow = calculate_dense_flow(previous, current, config)
        magnitude, angle = cv2.cartToPolar(flow[..., 0], flow[..., 1], angleInDegrees=True)
        hsv = np.zeros((*previous.shape, 3), dtype=np.uint8)
        hsv[..., 0] = np.mod(angle / 2, 180).astype(np.uint8)
        hsv[..., 1] = 255
        hsv[..., 2] = np.clip(magnitude / display_limit * 255, 0, 255).astype(np.uint8)
        arrows = cv2.cvtColor(previous, cv2.COLOR_GRAY2BGR)
        for y in range(6, previous.shape[0], 12):
            for x in range(6, previous.shape[1], 12):
                dx, dy = flow[y, x]
                if float(np.hypot(dx, dy)) >= .1:
                    end = (round(x + 4 * float(dx)), round(y + 4 * float(dy)))
                    cv2.arrowedLine(arrows, (x, y), end, (0, 220, 255), 1, tipLength=.3)
        yield np.concatenate((arrows, cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)), axis=1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="One video file")
    parser.add_argument("--stage", choices=("all", "gray", "regions", "flow"), default="all")
    parser.add_argument("--input-mode", choices=("catalog", "query"), default="catalog",
                        help="catalog: strict 25 FPS; query: adapt FPS and size like uploads")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/debug/preprocessing"),
                        help="Stage files are overwritten on rerun; use a separate directory per video")
    parser.add_argument("--flow-display-limit", type=float, default=5.0,
                        help="Raw magnitude in pixels/pair giving full brightness (display only)")
    args = parser.parse_args()
    if not np.isfinite(args.flow_display_limit) or args.flow_display_limit <= 0:
        parser.error("--flow-display-limit must be finite and positive")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    reader = load_gray_video if args.input_mode == "catalog" else load_query_video
    video = reader(args.input)
    summary = {
        "input": str(args.input.resolve()), "input_mode": args.input_mode, "stage": args.stage,
        "frame_shape": list(video.frames.shape), "fps": video.fps,
        "pair_count": video.pair_count, "preprocessing": video.preprocessing,
        "outputs": {},
        "sample_note": "PNGs sample output evenly in time; extraction does not use keyframes.",
    }
    stages = ("gray", "regions", "flow") if args.stage == "all" else (args.stage,)
    for stage in stages:
        if stage == "gray":
            frames = (cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR) for gray in video.frames)
            summary["outputs"]["gray"] = render_video(
                args.output_dir / "gray.mp4", frames, video.fps, video.frame_count)
        elif stage == "regions":
            regions = estimate_person_regions(video.frames)
            summary["valid_region_frames"] = int(regions.valid.sum())
            summary["outputs"]["regions"] = render_video(
                args.output_dir / "regions.mp4", region_frames(video, regions),
                video.fps, video.frame_count)
            masks = (cv2.cvtColor(mask.astype(np.uint8) * 255, cv2.COLOR_GRAY2BGR)
                     for mask in regions.masks)
            summary["outputs"]["mask"] = render_video(
                args.output_dir / "mask.mp4", masks, video.fps, video.frame_count)
            np.savez_compressed(args.output_dir / "regions.npz", masks=regions.masks,
                                boxes=regions.boxes, valid=regions.valid)
        else:
            summary["outputs"]["flow"] = render_video(
                args.output_dir / "flow.mp4", flow_frames(video, args.flow_display_limit),
                video.fps, video.pair_count)
            summary["flow_note"] = (
                "Raw Farneback flow, not body/background-compensated feature flow. "
                "Arrows x4 for display. Hue: image direction (right=0, down=90 degrees); "
                f"brightness saturates at {args.flow_display_limit:g} pixels/pair. "
                "Output i describes source frames i and i+1; T-1 output frames.")
        print(f"Rendered {stage}", flush=True)
    summary_path = args.output_dir / f"summary-{args.stage}.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
