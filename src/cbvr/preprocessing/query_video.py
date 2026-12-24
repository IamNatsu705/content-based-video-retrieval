"""Điều chỉnh video truy vấn mới theo quy ước lấy mẫu 25 Hz của kho.

Bộ đọc nghiêm ngặt của kho được giữ nguyên. Các khung hình truy vấn bao phủ
toàn bộ thời lượng đã giải mã: không cắt theo độ dài cố định, lặp video hay đệm thời gian.
FPS do OpenCV báo xác định đồng hồ nguồn (đầu vào có tốc độ khung hình không đổi).
"""

from math import ceil, isclose
from pathlib import Path

import cv2
import numpy as np

from .video_reader import DEFAULT_FPS, FPS_TOLERANCE, GrayVideo, VideoReadError, open_gray_frames


def load_query_video(video_path: str | Path) -> GrayVideo:
    """Lấy mẫu ở 25 Hz và thu vừa trong 160 x 120 mà không làm sai tỷ lệ khung hình.

    Mỗi thời điểm đích dùng khung hình nguồn có khoảng hiển thị chứa thời điểm đó.
    Phép giữ bậc không này bỏ bớt khung hình khi trên 25 FPS và lặp khung hình khi thấp hơn;
    việc lặp giữ đúng thời gian đã trôi qua nhưng không khôi phục chuyển động chưa quan sát.
    """
    frames = []
    source_count = 0
    with open_gray_frames(video_path) as (source_fps, source_frames):
        same_rate = isclose(source_fps, DEFAULT_FPS, rel_tol=0, abs_tol=FPS_TOLERANCE)
        clock_fps = DEFAULT_FPS if same_rate else source_fps

        for source_count, gray in enumerate(source_frames, start=1):
            if source_count == 1:
                height, width = gray.shape
                source_size = (width, height)
                scale = min(160 / width, 120 / height, 1.0)
                target_size = (max(1, round(width * scale)), max(1, round(height * scale)))

            # Số ảnh đích tính từ đầu video đến hết khoảng hiển thị của ảnh nguồn này.
            target_count = ceil(source_count * DEFAULT_FPS / clock_fps - 1e-9)
            copies = target_count - len(frames)
            if copies > 0:
                if target_size != source_size:
                    gray = cv2.resize(gray, target_size, interpolation=cv2.INTER_AREA)
                frames.extend([gray] * copies)

    if source_count < 2 or len(frames) < 2:
        raise VideoReadError(
            f"At least 2 source and sampled frames required, got {source_count}/{len(frames)}: {video_path}"
        )
    metadata = {
        "source_fps": source_fps,
        "source_frame_count": source_count,
        "source_width": width,
        "source_height": height,
        "source_duration_seconds": source_count / source_fps,
        "processed_fps": DEFAULT_FPS,
        "processed_frame_count": len(frames),
        "processed_width": target_size[0],
        "processed_height": target_size[1],
        "processed_duration_seconds": len(frames) / DEFAULT_FPS,
        "temporal_method": "identity" if same_rate else "zero_order_hold",
        "spatial_method": "identity" if target_size == source_size else "area_preserve_aspect",
        "duration_policy": "complete_video_no_crop_or_loop",
    }
    return GrayVideo(np.stack(frames), DEFAULT_FPS, metadata)
