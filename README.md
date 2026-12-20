# Content-Based Video Retrieval (CBVR)

Hệ thống môn Cơ sở dữ liệu đa phương tiện: tìm tối đa **5 video gần nhất theo nội dung**
từ một video truy vấn. Dự án dùng KTH Human Actions, sáu vector A–F, PostgreSQL 16 +
pgvector, FastAPI và giao diện giải thích bằng ảnh/bước trung gian.

[Tài liệu theo vai trò](docs/README.md) · [Hướng dẫn đóng góp](CONTRIBUTING.md) ·
[Đề bài](docs/00-source-documents/assignment.md) · [Demo chi tiết](docs/07-demo/demo-guide.md)

## Hệ thống hiện có

- Sáu vector độc lập: A16, B120, C24, D84, E48, F32; tổng 324 chiều.
  Giá trị chỉ lấy từ hình ảnh theo thời gian; nhãn, tên file và person ID không tham gia chấm điểm.
- PostgreSQL lưu snapshot, vector gốc float64, validity mask, chất lượng và profile chuẩn hóa.
  Video/ảnh/log nằm trên filesystem; **không dùng SQLite**.
- Sáu chỉ mục HNSW lấy ứng viên theo A–F; hệ thống hợp ID rồi chấm lại bằng
  vector gốc, mask, trọng số và support. Exact chỉ dùng để kiểm chứng ngoại tuyến.
- Query từ catalog hoặc upload MP4 mới; giao diện hiển thị Top-5, quality gate,
  khoảng cách/điểm A–F và ảnh xám, mask, vùng người, chuyển động.
- MP4 mới được lấy mẫu về 25 Hz và thu nhỏ giữ tỷ lệ, xử lý toàn bộ thời lượng.
  [Chín kịch bản đã đo](docs/06-evaluation/query-scenarios.md) gồm video độc lập
  và ngoài KTH; clip 0,4 s bị từ chối vì thiếu quan sát. S không phải bộ phát hiện lớp lạ.
- Snapshot đánh giá 25/11/2026: 599 video, P@5 thăm dò 80,10%, 558/599 query đủ Top-5.
  Đây không phải độ chính xác trên một tập kiểm thử cuối chưa từng dùng.
  [Phạm vi và số đo](docs/06-evaluation/evaluation.md).

## Chạy từ bản clone mới

Thực hiện lệnh từ **thư mục gốc repository**. Môi trường tham chiếu: Python 3.11,
Docker Desktop/Compose v2. Node.js chỉ cần nếu kiểm tra cú pháp JavaScript.
Không cần cài frontend bằng npm.

### 1. Python và cấu hình

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Linux/macOS dùng `python3.11 -m venv .venv`, `source .venv/bin/activate` và
`export PYTHONPATH=src`; chỉ sao chép `.env.example` nếu chưa có `.env`.

Sửa `POSTGRES_PASSWORD` và `DATABASE_URL` trong `.env` cho khớp (URL-encode ký tự
đặc biệt trong DSN). Python trên host kết nối `127.0.0.1`; container API dùng `db`.
Đổi `POSTGRES_PORT` thì phải sửa cả cổng trong DSN host. Không commit `.env`.

### 2. Dataset và sáu export

Git **không chứa video, export, log hay PDF riêng tư**. Nhận dataset từ nhóm
theo [đặc tả dữ liệu](docs/01-dataset/dataset-specification.md), đặt MP4 dưới
`data/raw/<hành-động>/`. Có thể nhận sáu export cùng phiên bản từ nhóm,
hoặc tự tạo bằng hướng dẫn [trích xuất toàn kho](docs/07-demo/demo-guide.md#2-tạo-sáu-export).

Các tên file bắt buộc:

| Nhóm | File dưới `outputs/extracted-features/` |
| --- | --- |
| A–D | `feature-a/all-videos.jsonl` … `feature-d/all-videos.jsonl` |
| E–F | `feature-e/all.jsonl`, `feature-f/all.jsonl` |

`extract_features.py` chỉ trích **một query**, không thay thế sáu export toàn kho.
Bản clone chưa có dữ liệu vẫn chạy được các unit test độc lập.

### 3. Nhập PostgreSQL và chạy web

```powershell
docker compose up -d db
python scripts/build_index.py
python -m uvicorn cbvr.api.main:app --host 127.0.0.1 --port 8000
```

Mở [giao diện](http://127.0.0.1:8000/), [health](http://127.0.0.1:8000/health)
hoặc [OpenAPI](http://127.0.0.1:8000/docs).
Nếu DB đã có catalog, không cần nhập lại. `build_index.py --force` công bố snapshot mới,
giữ snapshot gốc cũ; phải restart API sau khi nhập hoặc đổi chiến lược tìm kiếm.

Để chạy API bằng Docker thay cho Python host (vẫn cần dataset/export ở bước 2):

```powershell
docker compose build api
docker compose run --rm api python scripts/build_index.py
docker compose up -d api
```

Bỏ lệnh nhập nếu DB đã có catalog. Trên Linux, cấp quyền ghi thư mục `outputs/`
cho user container `cbvr` trước khi chạy; không dùng quyền ghi toàn cục `777`.
`docker compose down` giữ DB volume; **không thêm `-v`** nếu cần giữ dữ liệu.

## Các lệnh thường dùng

```powershell
# CLI phục vụ: video trong kho hoặc đường dẫn tới MP4 mới
python scripts/run_search.py data/raw/boxing/person01_boxing_d1.mp4
python scripts/extract_features.py data/queries/query.mp4 --output outputs/search-results/features.json
python scripts/run_search.py data/queries/query.mp4 --output outputs/search-results/query.json

# Kiểm chứng dữ liệu PostgreSQL với sáu export
python scripts/verify_postgres.py

# Đo HNSW so với exact ngoại tuyến; mặc định chỉ ghi báo cáo
python scripts/calibrate_hybrid_search.py
```

Với DB đã tạo trước migration 003, chạy `python scripts/migrate_database.py`
trước khi khởi động API mới. `--persist-limit 50` lưu `M` và `ef_search` của mức
đã đo; sau đó restart API để nhận cấu hình. Ở kho 599 video đã đo, HNSW chậm hơn
exact RAM, nên cần đo lại khi catalog thay đổi.
[Xem công thức, chỉ mục và giới hạn recall](docs/05-similarity-search/runtime-search.md).

## Kiểm thử

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python scripts/check_repository.py
python -m compileall -q src scripts tests
```

Test video thật tự bỏ qua nếu thiếu dataset; test PostgreSQL cần opt-in và DB riêng.
[Hướng dẫn kiểm thử, PR và an toàn dữ liệu](CONTRIBUTING.md).
GitHub Actions chạy unit test không cần dataset riêng, kiểm tra tài liệu và JavaScript;
kết quả CI chỉ có sau khi đẩy lên GitHub.

## Đọc mã ở đâu?

| Thư mục | Vai trò |
| --- | --- |
| `src/cbvr/preprocessing/` | Đọc video, vùng người, optical flow |
| `src/cbvr/features/` | Sáu nhóm A–F và trích query tích hợp |
| `src/cbvr/database/` | PostgreSQL repository và HNSW candidate provider |
| `src/cbvr/retrieval/` | Catalog, profile, quality gate và xếp hạng |
| `src/cbvr/api/` | API chính, UI chính và viewer log thí nghiệm riêng |
| `database/migrations/` | SQL schema hiện hành |
| `scripts/` | [Lệnh vận hành và thí nghiệm](scripts/README.md) |
| `tests/` | Unit/integration test |
| `docs/` | [Đặc tả, triển khai, đánh giá và kế hoạch](docs/README.md) |
| `data/`, `outputs/` | Dữ liệu cục bộ, không đưa lên Git |

## Giới hạn cần biết trước khi dùng

Input là MP4 được lấy mẫu về **25 Hz**, giữ toàn bộ thời lượng. Query thiếu bằng chứng có thể trả ít hơn 5 hoặc không có
kết quả; điểm similarity không phải xác suất. Chưa hiệu chỉnh từ chối video ngoài
miền KTH. Thiết kế BCNF đầy đủ là **thiết kế đích**, không phải toàn bộ schema đã triển khai.

Đây là bản nghiên cứu/demo local, chưa phải dịch vụ Internet: còn xác thực/TLS,
hạn mức tài nguyên decode, đồng bộ snapshot nhiều worker và kiểm thử tải.
Không mở trực tiếp cổng API/DB ra Internet.
[Việc còn lại và quyết định rà soát](docs/maintenance.md).

PDF nguồn riêng tư được giữ ngoài danh sách theo dõi. Nếu đã có trong commit cũ,
`.gitignore` và bỏ theo dõi **không xóa lịch sử Git**; xem checklist trước khi push
trong [CONTRIBUTING](CONTRIBUTING.md). Quyền sử dụng dataset/tài liệu bên ngoài cần
được kiểm tra riêng; repository chưa tự cấp giấy phép cho các tài liệu đó.
