"""Adapt new video queries to the catalog's 25 Hz sampling convention.

The strict catalog reader remains unchanged. Query frames cover the complete
decoded duration: no fixed-length crop, loop, or temporal padding is used.
OpenCV's reported FPS defines the source clock (constant-frame-rate input).
"""

from math import isclose, isfinite
from pathlib import Path

import cv2
import numpy as np

from .video_reader import DEFAULT_FPS, FPS_TOLERANCE, GrayVideo, VideoReadError, _to_grayscale


def load_query_video(video_path: str | Path) -> GrayVideo:
    """Sample at 25 Hz and fit within 160 x 120 without distorting aspect ratio.

    Each target time uses the source frame whose display interval contains it.
    This zero-order hold drops frames above 25 FPS and repeats frames below it;
    repeats preserve elapsed time, but cannot recover unobserved motion.
    """
    path = Path(video_path)
    if not path.is_file():
        raise VideoReadError(f"Video file not found: {path}")
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        capture.release()
        raise VideoReadError(f"Cannot open video: {path}")
    try:
        source_fps = float(capture.get(cv2.CAP_PROP_FPS))
        if not isfinite(source_fps) or source_fps <= 0:
            raise VideoReadError(f"Invalid video FPS: {path}")
        same_rate = isclose(source_fps, DEFAULT_FPS, rel_tol=0, abs_tol=FPS_TOLERANCE)
        clock_fps = DEFAULT_FPS if same_rate else source_fps
        frames = []
        source_count = 0
        source_shape = None
        target_size = None
        while True:
            success, frame = capture.read()
            if not success:
                break
            if frame is None:
                raise VideoReadError(f"Empty decoded frame at index {source_count}: {path}")
            gray = _to_grayscale(frame, source_count)
            if source_shape is None:
                source_shape = gray.shape
                height, width = source_shape
                scale = min(160 / width, 120 / height, 1.0)
                target_size = (max(1, round(width * scale)), max(1, round(height * scale)))
            elif gray.shape != source_shape:
                raise VideoReadError(f"Frame size changed at index {source_count}: {path}")
            # Target j belongs to source i when floor(j * source_fps / 25) == i.
            # The epsilon avoids an extra output at a floating-point boundary.
            interval_end = (source_count + 1) * DEFAULT_FPS / clock_fps
            if len(frames) < interval_end - 1e-9:
                if (gray.shape[1], gray.shape[0]) != target_size:
                    gray = cv2.resize(gray, target_size, interpolation=cv2.INTER_AREA)
                while len(frames) < interval_end - 1e-9:
                    frames.append(gray)
            source_count += 1
        if source_count < 2 or len(frames) < 2:
            raise VideoReadError(
                f"At least 2 source and sampled frames required, got {source_count}/{len(frames)}: {path}"
            )
        metadata = {
            "source_fps": source_fps,
            "source_frame_count": source_count,
            "source_width": source_shape[1], "source_height": source_shape[0],
            "source_duration_seconds": source_count / source_fps,
            "processed_fps": DEFAULT_FPS, "processed_frame_count": len(frames),
            "processed_width": target_size[0], "processed_height": target_size[1],
            "processed_duration_seconds": len(frames) / DEFAULT_FPS,
            "temporal_method": "identity" if same_rate else "zero_order_hold",
            "spatial_method": "identity" if target_size == (source_shape[1], source_shape[0]) else "area_preserve_aspect",
            "duration_policy": "complete_video_no_crop_or_loop",
        }
        return GrayVideo(np.stack(frames), DEFAULT_FPS, metadata)
    finally:
        capture.release()
