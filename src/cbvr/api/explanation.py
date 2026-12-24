"""Các quan sát trực quan gọn nhẹ từ lần trích xuất thực tế, không lấy từ nhãn."""

from base64 import b64encode

import cv2
import numpy as np

from cbvr.features.combined import GROUPS, GROUP_NAMES
from cbvr.features.feature_f import feature_f_cell_intersections


GROUP_TITLES = dict(zip(GROUPS, (
    "A · Dịch chuyển toàn thân", "B · Vị trí và hướng cử động",
    "C · Phối hợp hai phía", "D · Nhịp và diễn biến",
    "E · Hình dạng và mức xám", "F · Thay đổi quanh người",
)))


def png(image):
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise ValueError("Cannot encode intermediate image")
    return "data:image/png;base64," + b64encode(encoded).decode("ascii")


def compare_features(extracted, stored):
    """Phân biệt bằng tuyệt đối và gần bằng về số học; không thay đổi thứ hạng."""
    comparison = {}
    for group in stored:
        new, old = extracted[group], stored[group]
        comparison[group] = {
            'masks_equal': bool(np.array_equal(new.valid, old.valid)),
            'vectors_exact': bool(np.array_equal(new.vector, old.vector)),
            'max_absolute_difference': float(np.max(np.abs(new.vector - old.vector))),
            'numerically_close': bool(np.allclose(new.vector, old.vector, rtol=1e-6, atol=1e-6)),
        }
    return {
        'matches_stored_features': all(g['masks_equal'] and g['vectors_exact'] for g in comparison.values()),
        'numerically_equivalent': all(g['masks_equal'] and g['numerically_close'] for g in comparison.values()),
        'comparison_tolerance': {'rtol': 1e-6, 'atol': 1e-6}, 'comparison': comparison,
    }


class VisualTrace:
    """Chỉ giữ sáu khung hình đại diện; các mảng đầy đủ vẫn ở bộ trích xuất."""

    def __init__(self):
        self.samples = []
        self.temporal = {}

    def __call__(self, group, video, diagnostics):
        positions = np.unique(np.linspace(0, video.pair_count - 1, 6, dtype=int))
        if group == "b":
            for index in positions:
                gray = video.frames[index]
                mask = diagnostics.regions.masks[index]
                overlay = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
                overlay[mask] = (overlay[mask] * .5 + np.array([60, 200, 90]) * .5).astype(np.uint8)
                motion = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
                if diagnostics.regions.valid[index]:
                    x, y, width, height = map(int, diagnostics.regions.boxes[index])
                    cv2.rectangle(overlay, (x, y), (x + width, y + height), (0, 210, 255), 1)
                    for row in range(6):
                        for col in range(2):
                            cell = row * 2 + col
                            x0, y0 = int(x + col * width / 2), int(y + row * height / 6)
                            x1, y1 = int(x + (col + 1) * width / 2), int(y + (row + 1) * height / 6)
                            cv2.rectangle(motion, (x0, y0), (x1, y1), (100, 170, 180), 1)
                            if diagnostics.cell_valid[index, cell]:
                                center = ((x0 + x1) // 2, (y0 + y1) // 2)
                                # Luồng chuyển động tương đối đã được chuẩn hóa theo chiều cao.
                                # Hoàn nguyên chuẩn hóa và phóng đại 4 lần chỉ để hiển thị mũi tên.
                                delta = diagnostics.cell_mean_vectors[index, cell] * max(height, 12) * 4
                                end = tuple(np.rint(np.array(center) + delta).astype(int))
                                cv2.arrowedLine(motion, center, end, (0, 230, 255), 1, tipLength=.3)
                self.samples.append({
                    "frame": int(index), "seconds": float(index / video.fps),
                    "region_valid": bool(diagnostics.regions.valid[index]),
                    "motion_valid": bool(diagnostics.pair_valid[index]),
                    "gray": png(gray), "mask": png(mask.astype(np.uint8) * 255),
                    "region": png(overlay), "motion": png(motion),
                })
        elif group == "d":
            self.temporal = {
                "activity": np.where(diagnostics.row_valid, diagnostics.row_activity, np.nan).tolist(),
                "valid": diagnostics.row_valid.tolist(),
                "longest_start": diagnostics.longest_segment_start.tolist(),
                "longest_stop": diagnostics.longest_segment_stop.tolist(),
            }
            # JSON không hỗ trợ NaN; biểu đồ vẫn hiển thị khoảng trống tại nơi thiếu dữ liệu.
            self.temporal["activity"] = [[v if np.isfinite(v) else None for v in row]
                                         for row in self.temporal["activity"]]
        elif group == "e":
            for sample, index in zip(self.samples, positions, strict=True):
                sample["person32"] = png(diagnostics.normalized_images[index])
                sample["person32_valid"] = bool(diagnostics.frame_valid[index])
        elif group == "f":
            for sample, index in zip(self.samples, positions, strict=True):
                difference = cv2.absdiff(video.frames[index], video.frames[index + 1])
                image = cv2.cvtColor(video.frames[index], cv2.COLOR_GRAY2BGR)
                if diagnostics.pair_valid[index]:
                    bounds, valid, _ = feature_f_cell_intersections(
                        diagnostics.regions.boxes[index], video.frames[index].shape)
                    for cell in np.flatnonzero(valid):
                        x0, y0, x1, y1 = bounds[cell]
                        image[y0:y1, x0:x1][difference[y0:y1, x0:x1] > 12] = (40, 60, 245)
                        cv2.rectangle(image, (x0, y0), (x1 - 1, y1 - 1), (70, 200, 250), 1)
                sample["difference"] = png(image)
                sample["difference_valid"] = bool(diagnostics.pair_valid[index])

    def to_dict(self):
        return {"samples": self.samples, "temporal": self.temporal,
                "motion_note": "Mũi tên là flow tương đối trung bình từng ô B, phóng đại 4 lần để quan sát; không phải vận tốc vật lý."}


def explain_query(engine, query):
    groups = []
    for group in GROUPS:
        q, p = query[group], engine.profile.groups[group]
        fields = []
        for index, name in enumerate(GROUP_NAMES[group]):
            fields.append({"name": name, "value": float(q.vector[index]),
                           "valid": bool(q.valid[index]), "active": bool(p.active[index]),
                           "mean": float(p.mean[index]), "scale": float(p.scale[index]),
                           "z": float((q.vector[index] - p.mean[index]) / p.scale[index])
                           if q.valid[index] and p.active[index] else None})
        groups.append({"group": group, "title": GROUP_TITLES[group],
                       "usable": engine.query_group_usable(group, q),
                       "dimension": len(fields), "valid_dimensions": int(q.valid.sum()),
                       "observations": q.count, "observation_ratio": q.ratio,
                       "weight": engine.profile.weights[group],
                       "distance_scale": p.distance_scale, "fields": fields})
    return {"groups": groups, "thresholds": engine.profile.thresholds,
            "formula": "z=(x−mean)/std; d=√mean((zq−zv)²) trên chiều hợp lệ chung; s=2^(−d/m); S=Σ(w·s)/Σw.",
            "note": "S là điểm xếp hạng, không phải xác suất cùng hành động. Dữ liệu thiếu không được tính như số 0 quan sát được."}
