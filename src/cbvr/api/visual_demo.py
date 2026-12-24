"""Giao diện duyệt cục bộ, chỉ đọc kết quả đánh giá độ tương đồng có trọng số đã tính sẵn."""

from __future__ import annotations

import json
import base64
import binascii
import hmac
import threading
from pathlib import Path

import cv2
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles


ROOT = Path(__file__).resolve().parents[3]
REPORT_DIR = ROOT / "outputs" / "evaluation" / "weighted-similarity"
DATASET_DIR = ROOT / "data" / "raw"
CACHE_DIR = ROOT / "outputs" / "visual-demo" / "webm-cache"
STATIC_DIR = Path(__file__).with_name("visual_demo_static")
SCENARIOS = (
    "raw_design",
    "normalized_equal",
    "normalized_semantic",
    "normalized_reliability",
)


def load_results(report_dir: Path = REPORT_DIR) -> tuple[dict[str, dict], dict[int, dict]]:
    """Lập chỉ mục cả bốn kịch bản đã đánh giá mà không tính lại đặc trưng."""
    log_path = report_dir / "query_results.jsonl"
    profile_path = report_dir / "fold_profiles.json"
    if not log_path.is_file() or not profile_path.is_file():
        raise RuntimeError(
            "Chưa có log weighted-similarity. Chạy python scripts/evaluate_weighted_similarity.py trước."
        )
    results: dict[str, dict] = {}
    with log_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            path, scenario = row["path"], row["scenario"]
            if scenario not in SCENARIOS or scenario in results.setdefault(path, {}):
                raise RuntimeError(f"Log trùng hoặc sai cấu hình: {path}, {scenario}")
            results[path][scenario] = row
    for path, scenarios in results.items():
        if set(scenarios) != set(SCENARIOS):
            raise RuntimeError(f"Thiếu cấu hình trong log: {path}")
    profiles = {
        item["fold"]: item["normalization"]
        for item in json.loads(profile_path.read_text(encoding="utf-8"))
    }
    return results, profiles


def dataset_file(path: str, allowed_paths: set[str], dataset_dir: Path = DATASET_DIR) -> Path:
    """Chỉ phân giải các đường dẫn video thực sự có trong nhật ký đánh giá."""
    if path not in allowed_paths or not path.startswith("data/raw/"):
        raise ValueError("Video không nằm trong kết quả đánh giá")
    root = dataset_dir.resolve()
    target = (root / path.removeprefix("data/raw/")).resolve()
    if not target.is_relative_to(root) or target.suffix.lower() != ".mp4" or not target.is_file():
        raise ValueError("Đường dẫn video không hợp lệ")
    return target


def transcode_webm(source: Path, target: Path) -> None:
    """Chỉ chuyển video FMP4 của bộ dữ liệu sang VP8 phù hợp với trình duyệt khi có yêu cầu."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.stem + ".building.webm")
    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        raise RuntimeError(f"Không đọc được video: {source.name}")
    writer = None
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        fps = fps if 1 <= fps <= 120 else 25.0
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if width < 1 or height < 1:
            raise RuntimeError(f"Video không có kích thước hợp lệ: {source.name}")
        writer = cv2.VideoWriter(
            str(temporary), cv2.VideoWriter_fourcc(*"VP80"), fps, (width, height)
        )
        if not writer.isOpened():
            raise RuntimeError("OpenCV không có bộ mã hóa VP8/WebM")
        frames = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            writer.write(frame)
            frames += 1
        if frames == 0:
            raise RuntimeError(f"Video không có khung hình đọc được: {source.name}")
    finally:
        capture.release()
        if writer is not None:
            writer.release()
    temporary.replace(target)


def is_authorized(header: str | None, password: str) -> bool:
    """Kiểm tra một bộ thông tin xác thực HTTP Basic mà không ghi nhật ký hay lộ mật khẩu."""
    if not header or not header.startswith("Basic "):
        return False
    try:
        raw = base64.b64decode(header[6:], validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return False
    username, separator, supplied = raw.partition(":")
    return bool(separator) and hmac.compare_digest(username, "viewer") and hmac.compare_digest(supplied, password)


def create_app(
    report_dir: Path = REPORT_DIR,
    dataset_dir: Path = DATASET_DIR,
    cache_dir: Path = CACHE_DIR,
    password: str | None = None,
) -> FastAPI:
    if password is not None and len(password) < 12:
        raise ValueError("Mật khẩu chia sẻ cần ít nhất 12 ký tự")
    rows, profiles = load_results(report_dir)
    allowed_paths = set(rows)
    for scenarios in rows.values():
        for row in scenarios.values():
            allowed_paths.update(hit["path"] for hit in row["top5"])

    app = FastAPI(title="CBVR Visual Evaluation", docs_url=None, redoc_url=None)
    app.state.rows = rows
    app.state.profiles = profiles
    app.state.allowed_paths = allowed_paths
    app.state.video_locks = {}
    app.state.lock_guard = threading.Lock()

    if password is not None:
        @app.middleware("http")
        async def require_password(request: Request, call_next):
            if not is_authorized(request.headers.get("authorization"), password):
                return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="CBVR visual demo"'})
            return await call_next(request)

    @app.get("/api/queries")
    def queries() -> dict:
        items = []
        for path in sorted(rows):
            row = rows[path]["normalized_semantic"]
            items.append({
                "path": path,
                "person": row["person"],
                "label": row["label"],
                "served": row["served"],
            })
        return {"queries": items, "scenarios": SCENARIOS}

    @app.get("/api/query")
    def query(path: str = Query(...)) -> dict:
        scenarios = rows.get(path)
        if scenarios is None:
            raise HTTPException(404, "Không tìm thấy truy vấn trong log")
        fold = scenarios["normalized_semantic"]["fold"]
        return {"path": path, "rows": scenarios, "profile": profiles[fold]}

    @app.get("/api/video")
    def video(path: str = Query(...)) -> FileResponse:
        try:
            source = dataset_file(path, allowed_paths, dataset_dir)
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        relative = source.relative_to(dataset_dir.resolve())
        target = cache_dir / relative.with_suffix(".webm")
        with app.state.lock_guard:
            lock = app.state.video_locks.setdefault(path, threading.Lock())
        with lock:
            if not target.is_file() or target.stat().st_mtime < source.stat().st_mtime:
                try:
                    transcode_webm(source, target)
                except RuntimeError as exc:
                    raise HTTPException(500, str(exc)) from exc
        return FileResponse(target, media_type="video/webm")

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="visual-demo")
    return app


# Khởi tạo tường minh qua scripts/run_visual_demo.py hoặc uvicorn --factory.
# Nhập các hàm hỗ trợ không được kéo theo việc tải các tệp kết quả đánh giá riêng tư.
