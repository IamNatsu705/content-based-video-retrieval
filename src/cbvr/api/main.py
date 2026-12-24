"""Ứng dụng FastAPI để tìm kiếm video trong kho và video mới tải lên."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from functools import lru_cache
import os
from pathlib import Path
import tempfile
import threading
from time import perf_counter

import cv2
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from cbvr.database.hybrid_search import PostgresHnswCandidateProvider
from cbvr.database.postgres_repository import (
    DatabaseUnavailable,
    database_summary,
    load_database,
)
from cbvr.features.combined import extract_all_from_path, extract_query_from_path
from cbvr.retrieval.catalog import canonical_id
from cbvr.retrieval.engine import CandidateRetrievalError, HybridSearchEngine, query_from_combined
from .explanation import VisualTrace, explain_query, compare_features


ROOT = Path(__file__).resolve().parents[3]
DATASET = ROOT / "data" / "raw"
STATIC = Path(__file__).with_name("search_static")
MEDIA_CACHE = ROOT / "outputs" / "visual-demo" / "search-webm-cache"
MAX_UPLOAD_BYTES = 128 * 1024 * 1024
MAX_CONCURRENT_EXTRACTIONS = max(1, int(os.getenv('MAX_CONCURRENT_EXTRACTIONS', '1')))
EXTRACTION_SLOTS = asyncio.Semaphore(MAX_CONCURRENT_EXTRACTIONS)


@lru_cache(maxsize=1)
def search_engine() -> HybridSearchEngine:
    catalog, profile, settings = load_database(include_settings=True)
    provider = PostgresHnswCandidateProvider(
        catalog_id=str(settings['catalog_id']),
        catalog=catalog,
        profile=profile,
        candidate_limit=int(settings['candidate_limit']),
        ef_search=int(settings['ef_search']),
    )
    return HybridSearchEngine(catalog, profile, provider)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    if search_engine.cache_info().currsize:
        engine = search_engine()
        engine.provider.close()


app = FastAPI(title="Content-Based Video Retrieval API", version="1.1", lifespan=lifespan)
app.state.media_locks = {}
app.state.media_lock_guard = threading.Lock()


def transcode_webm(source: Path, target: Path) -> None:
    """Chuyển luồng FMP4 của KTH sang VP8 phù hợp với trình duyệt khi truy cập lần đầu."""

    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.stem + ".building.webm")
    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        raise RuntimeError(f"Cannot read catalog video: {source.name}")
    writer = None
    try:
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        fps = fps if 1 <= fps <= 120 else 25.0
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if width < 1 or height < 1:
            raise RuntimeError("Catalog video has invalid dimensions")
        writer = cv2.VideoWriter(
            str(temporary), cv2.VideoWriter_fourcc(*"VP80"), fps, (width, height)
        )
        if not writer.isOpened():
            raise RuntimeError("OpenCV cannot create VP8/WebM media")
        frames = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            writer.write(frame)
            frames += 1
        if frames == 0:
            raise RuntimeError(f"Catalog video has no decodable frames: {source.name}")
    finally:
        capture.release()
        if writer is not None:
            writer.release()
    temporary.replace(target)


@app.get("/health")
def health():
    try:
        summary = database_summary()
    except (DatabaseUnavailable, FileNotFoundError, ValueError, OSError) as error:
        return JSONResponse(status_code=503, content={"status": "not_ready", "backend": "postgresql", "detail": str(error)})
    return {"status": "ok", **summary}


@app.get("/api/videos")
def videos() -> dict[str, object]:
    try:
        engine = search_engine()
    except (DatabaseUnavailable, FileNotFoundError, ValueError, OSError) as error:
        raise HTTPException(503, str(error)) from error
    return {"videos": engine.catalog.video_ids, "count": len(engine.catalog.video_ids)}


@app.get("/api/search/catalog")
def search_catalog(video_id: str = Query(...), k: int = Query(5, ge=1, le=5)) -> dict[str, object]:
    try:
        engine = search_engine()
        query = engine.catalog_query(video_id)
    except KeyError as error:
        raise HTTPException(404, "Catalog video not found") from error
    except (DatabaseUnavailable, FileNotFoundError, ValueError, OSError) as error:
        raise HTTPException(503, str(error)) from error
    try:
        result = engine.search(query, k=k, exclude_id=video_id)
    except CandidateRetrievalError as error:
        raise HTTPException(503, str(error)) from error
    return {"query": video_id, "profile": "semantic-exact-v1", **result,
            "explanation": explain_query(engine, query), "extraction_seconds": 0,
            "source": "stored_features"}


def catalog_path(video_id: str) -> Path:
    try:
        engine = search_engine()
    except (DatabaseUnavailable, ValueError, OSError) as error:
        raise HTTPException(503, str(error)) from error
    position = engine.index.get(canonical_id(video_id))
    if position is None:
        raise HTTPException(404, "Catalog video not found")
    stored = engine.catalog.video_ids[position]
    target = (DATASET / stored.removeprefix("data/raw/")).resolve()
    if not target.is_relative_to(DATASET.resolve()) or not target.is_file():
        raise HTTPException(404, "Catalog media not found")
    return target


@lru_cache(maxsize=8)
def catalog_trace(video_id: str, modified_ns: int) -> dict:
    # Bộ nhớ đệm nhỏ chỉ phục vụ hình minh họa giảng dạy, không dùng để xếp hạng.
    trace = VisualTrace()
    started = perf_counter()
    extracted = extract_all_from_path(catalog_path(video_id), observer=trace)
    stored = search_engine().catalog_query(video_id)
    return {**trace.to_dict(), **compare_features(extracted.groups, stored),
            "source": "reextracted_for_visualization", "seconds": perf_counter() - started}


@app.get("/api/explain/catalog")
def explain_catalog(video_id: str = Query(...)) -> dict:
    path = catalog_path(video_id)
    return catalog_trace(video_id, path.stat().st_mtime_ns)


@app.post("/api/search/upload")
async def search_upload(
    request: Request,
    filename: str = Query("query.mp4"),
    k: int = Query(5, ge=1, le=5),
) -> dict[str, object]:
    """Nhận phần thân yêu cầu chứa dữ liệu MP4 thô mà không cần python-multipart."""

    request_started = perf_counter()
    if not filename.lower().endswith(".mp4"):
        raise HTTPException(415, "Only MP4 query files are accepted")
    declared = request.headers.get("content-length")
    if declared is not None:
        try:
            declared_size = int(declared)
        except ValueError as error:
            raise HTTPException(400, "Invalid Content-Length") from error
        if declared_size > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "Query video is larger than 128 MiB")
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as temporary:
            temporary_path = Path(temporary.name)
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Query video is larger than 128 MiB")
                temporary.write(chunk)
        if size == 0:
            raise HTTPException(400, "Query video is empty")
        received_at = perf_counter()
        trace = VisualTrace()
        # Trích xuất đặc trưng tốn nhiều CPU/RAM. Giới hạn số tác vụ trên mỗi tiến trình
        # xử lý để tải lên dồn dập không làm cạn bộ nhớ và khiến kiểm tra sức khỏe mất phản hồi.
        async with EXTRACTION_SLOTS:
            extraction_started = perf_counter()
            extracted = await asyncio.to_thread(
                extract_query_from_path, temporary_path, observer=trace
            )
        engine = search_engine()
        query = query_from_combined(extracted)
        result = await asyncio.to_thread(
            engine.search,
            query,
            k=k,
        )
        response = {
            "query": filename,
            "profile": "semantic-exact-v1",
            "extraction_seconds": extracted.elapsed_seconds,
            "preprocessing": extracted.preprocessing,
            "timings": {
                "receive_seconds": received_at - request_started,
                "queue_seconds": extraction_started - received_at,
                "decode_normalize_seconds": extracted.decode_seconds,
                "extract_seconds": extracted.elapsed_seconds,
                "search_seconds": float(result["ranking_ms"]) / 1000,
            },
            "explanation": explain_query(engine, query),
            "visuals": {**trace.to_dict(), "source": "query_extraction"},
            "source": "uploaded_video",
            **result,
        }
        # Bao gồm tạo phần giải thích và hình minh họa; thời gian tuần tự hóa và truyền HTTP
        # được phía máy khách đo riêng, không tính bằng đồng hồ phía máy chủ này.
        response["timings"]["server_processing_seconds"] = perf_counter() - request_started
        return response
    except HTTPException:
        raise
    except (DatabaseUnavailable, CandidateRetrievalError) as error:
        raise HTTPException(503, str(error)) from error
    except (FileNotFoundError, ValueError, OSError) as error:
        raise HTTPException(422, str(error)) from error
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


@app.get("/api/video")
def video(video_id: str = Query(...)) -> FileResponse:
    try:
        engine = search_engine()
    except (DatabaseUnavailable, FileNotFoundError, ValueError, OSError) as error:
        raise HTTPException(503, str(error)) from error
    position = engine.index.get(canonical_id(video_id))
    if position is None:
        raise HTTPException(404, "Catalog video not found")
    root = DATASET.resolve()
    stored_id = engine.catalog.video_ids[position]
    relative = stored_id.removeprefix("data/raw/")
    target = (root / relative).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise HTTPException(404, "Catalog media file not found")
    cached = MEDIA_CACHE / Path(relative).with_suffix(".webm")
    with app.state.media_lock_guard:
        lock = app.state.media_locks.setdefault(stored_id, threading.Lock())
    with lock:
        if not cached.is_file() or cached.stat().st_mtime < target.stat().st_mtime:
            try:
                transcode_webm(target, cached)
            except RuntimeError as error:
                raise HTTPException(500, str(error)) from error
    return FileResponse(cached, media_type="video/webm")


app.mount("/", StaticFiles(directory=STATIC, html=True), name="search-ui")
