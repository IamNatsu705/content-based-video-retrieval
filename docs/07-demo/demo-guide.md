# Hướng dẫn demo hệ thống CBVR

Đọc [kịch bản bảo vệ theo đề bài](assignment-completion.md) để trình bày các bước
trung gian và trả lời lý do lựa chọn. [Báo cáo kiểm chứng PostgreSQL](../06-evaluation/postgres-validation.md)
phân biệt kết quả đo, đánh giá thăm dò và phần chưa nghiệm thu.
[Hướng dẫn log và ảnh trung gian](intermediate-evidence-guide.md) chỉ rõ cách tái sinh bộ
minh chứng có SHA-256 của đúng phiên bản code dùng trong báo cáo.

## 1. Chuẩn bị

Môi trường tham chiếu Python 3.11, PostgreSQL 16 (Compose cung cấp) và các gói trong
`requirements.txt`. Từ thư mục gốc, kích hoạt môi trường trước:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
```

Dataset gồm 599 tệp MP4 phải nằm dưới `data/raw/`. Sáu tệp JSONL đầy đủ A–F phải có
trong `outputs/extracted-features/`; có thể tạo lại chúng bằng các lệnh
`scripts/extract_feature_a.py` đến `scripts/extract_feature_f.py`.

Nếu chưa có `.env`, sao chép `.env.example` và chỉnh mật khẩu/DSN cho khớp.
Không ghi đè `.env` đang có. Python trên Windows dùng `127.0.0.1:5432`;
API trong Compose dùng `db:5432` tự động. Khởi động Docker Desktop trước.

## 2. Tạo sáu export

Bỏ qua bước này nếu đã nhận đủ sáu JSONL cùng phiên bản từ nhóm. Các lệnh dưới
chạy từ repo root, quét `data/raw/` và tạo đúng tên file importer yêu cầu:

```powershell
python scripts/extract_feature_a.py data/raw --output outputs/extracted-features/feature-a/all-videos.jsonl --log-file outputs/intermediate-results/feature-a/extraction-all.log
python scripts/extract_feature_b.py data/raw --output outputs/extracted-features/feature-b/all-videos.jsonl --log-file outputs/intermediate-results/feature-b/extraction-all.log
python scripts/extract_feature_c.py data/raw --output outputs/extracted-features/feature-c/all-videos.jsonl --log-file outputs/intermediate-results/feature-c/extraction-all.log
python scripts/extract_feature_d.py data/raw --output outputs/extracted-features/feature-d/all-videos.jsonl --log-file outputs/intermediate-results/feature-d/extraction-all.log
python scripts/extract_feature_e.py data/raw --output outputs/extracted-features/feature-e/all.jsonl --log-file outputs/intermediate-results/feature-e/extraction-all.log
python scripts/extract_feature_f.py data/raw --output outputs/extracted-features/feature-f/all.jsonl --log-file outputs/intermediate-results/feature-f/extraction-all.log
```

Các lệnh có thể tốn nhiều thời gian và ghi đè output đã chọn; dùng thư mục khác
để đối chiếu phiên bản. Dừng nếu script có lỗi, không nhập lẫn export dở dang.
Đây là batch độc lập từng nhóm; `extract_features.py` chỉ trích một query.
Muốn ảnh/manifest dùng cho báo cáo, xem [minh chứng trung gian](intermediate-evidence-guide.md).

## 3. Xây kho tìm kiếm

```powershell
docker compose up -d db
python scripts/build_index.py
```

Lệnh đọc chéo sáu JSONL, kiểm tra cùng tập video, vector hữu hạn và đúng số chiều,
tạo validity mask từ quality, fit chuẩn hóa/calibration không dùng nhãn, rồi nhập
PostgreSQL và công bố catalog mới trong một giao dịch. Kết quả đúng hiện tại là
599 video và 3.594 bản ghi nhóm; `/health` báo backend `postgresql` và catalog_id.

Mặc định từ chối khi đã có kho active. `--force` công bố phiên bản mới và giữ
phiên bản cũ, không xóa dữ liệu cũ:

```powershell
python scripts/build_index.py --force
```

## 4. Truy vấn bằng CLI

Video đã có trong kho, không cần trích lại:

```powershell
python scripts/run_search.py data/raw/boxing/person01_boxing_d1.mp4
```

Tệp MP4 mới, được trích A–F trước khi xếp hạng:

```powershell
python scripts/run_search.py C:\path\to\query.mp4 --output outputs/search-results/query.json
```

Mỗi kết quả gồm similarity, support, các nhóm đã dùng, khoảng cách từng nhóm và tỷ lệ
chiều hợp lệ chung. `similarity` là điểm hiệu chỉnh để xếp hạng, không phải xác suất.

## 5. Demo web và API

```powershell
$env:PYTHONPATH = "src"
python -m uvicorn cbvr.api.main:app --host 127.0.0.1 --port 8000
```

Mở `http://127.0.0.1:8000/`. Giao diện cho phép chọn video trong kho hoặc upload một
tệp MP4 mới. Các endpoint chính:

- `GET /health`: trạng thái database và số video;
- `GET /api/videos`: danh sách catalog;
- `GET /api/search/catalog?video_id=...&k=5`: tìm từ catalog;
- `GET /api/explain/catalog?video_id=...`: trích lại ảnh trung gian, đối chiếu vector/mask với kho;
- `POST /api/search/upload?filename=query.mp4&k=5`: body là bytes MP4;
- `GET /api/video?video_id=...`: phát video kết quả đã allowlist.

Upload giới hạn 128 MiB và tệp tạm luôn được xóa sau truy vấn. API không dùng tên tệp,
nhãn hành động hay person ID để tạo vector, chuẩn hóa hoặc xếp hạng.

MP4 mới không cần đúng 25 FPS: bộ thích nghi lấy mẫu theo thời gian về 25 Hz,
thu nhỏ giữ tỷ lệ trong 160 × 120 và xử lý toàn bộ thời lượng. API/CLI trả
`preprocessing` (FPS, thời lượng, số frame, kích thước trước/sau); API trả thêm
`timings` cho nhận file, chờ lượt, giải mã, trích và tìm kiếm. Giao diện đo thời gian
HTTP riêng, gồm cả nhận JSON/ảnh. Clip quá ngắn có thể báo `insufficient_features`.
Xem [nguồn video và lệnh tạo chín kịch bản](../06-evaluation/query-scenarios.md)
để demo 10/23,976/30 FPS, 0,4–23 giây và nội dung ngoài KTH. Video ngoài KTH vẫn
có thể có S cao; hệ thống chưa có bộ từ chối theo ngữ nghĩa.

Giao diện gồm bốn tab. Sau khi tìm, mở “Các bước trung gian” và bấm “Xem ảnh trung
gian” đối với query trong kho. Với upload, ảnh có sẵn từ lần trích query. Tab
“Đặc trưng & điểm số” hiển thị giá trị gốc, validity, mean/std, z-score, nhóm đủ
điều kiện, khoảng cách và đóng góp vào tổng điểm. Nút “Tải báo cáo JSON” xuất kết
quả và ảnh đã tải; chọn nguồn catalog/upload rõ ràng trước khi bấm tìm.

Khi xây lại DB, khởi động lại API để nạp snapshot mới. Chỉ bind `127.0.0.1` khi demo.

## 6. Kiểm chứng nhanh

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python scripts/verify_postgres.py
python -m compileall -q src scripts tests
node --check src/cbvr/api/search_static/app.js
python scripts/smoke_test_runtime.py --base-url http://127.0.0.1:8000
```

Kiểm chứng PostgreSQL: toàn bộ 599 kết quả query và các vector/mask/quality/profile
khớp JSONL gốc; catalog query trả Top-5; bản sao đổi tên của `person01_boxing_d1.mp4` được trích đủ sáu nhóm và
tìm lại bản gốc ở hạng 1 với similarity 1,0.

Smoke còn kiểm tra ca `person16_boxing_d2.mp4` bị từ chối do chỉ có 14 quan sát,
sáu mốc ảnh của mỗi ca và vector/mask trích lại khớp DB. JSON/PNG nằm trong
`outputs/evaluation/postgres-runtime-smoke/`. Ngày 26/11/2026, giao diện cũng đã được
kiểm thử trực tiếp trên Chrome ở cửa sổ desktop: tra cứu trong kho và MP4 tải lên,
Top-5, giải thích điểm, hai mốc ảnh, thông báo thiếu quan sát, phát WebM, điều khiển
bằng Tab/Enter và tải JSON. Bản xem trước của các MP4 thử chuẩn tải lên không phát
trong Chrome; có thể tiếp tục tra cứu và xem ảnh giải mã ở tab trung gian.

## 7. Giới hạn vận hành

- Reader xây kho kiểm tra 25 FPS theo hợp đồng KTH; query được lấy mẫu về 25 Hz,
  giữ toàn thời lượng. Chưa kiểm chứng FPS biến thiên theo timestamp từng frame.
- Hệ thống chưa được hiệu chỉnh để từ chối video ngoài miền KTH; Top-5 chỉ là gần nhất
  trong kho, không bảo đảm nội dung thực sự thuộc một trong sáu hành động.
- Sáu chỉ mục HNSW lấy ứng viên; API và CLI hợp ID rồi chấm lại bằng vector gốc,
  mask và quality gate. Exact chỉ dùng để đối chiếu ngoại tuyến. Kho 599 video
  chưa cho thấy lợi thế tốc độ của HNSW; cần đo lại trên catalog mới.
- API cache snapshot; sau khi nhập lại phải restart. Chưa tự đồng bộ cache nhiều worker.
- Docker PostgreSQL và API Python trên host đã được kiểm tra; đọc báo cáo để biết
  phạm vi kiểm thử container API và giới hạn triển khai công khai.

Test PostgreSQL có ghi dữ liệu chỉ chạy khi đặt `CBVR_TEST_DATABASE_URL` tới DB
riêng có tên kết thúc `_test` (ví dụ cbvr_test). Không trỏ biến này vào DB demo.
Đặt `CBVR_INTEGRATION_TESTS=1` để bật các test ảnh/query thật dùng DB demo chỉ đọc.
Không đặt các biến này thì bộ test thông thường sẽ báo skip rõ các ca tích hợp.

Nếu chạy API bằng Docker Linux với đặc trưng trích trên Windows, UI có thể báo
gần bằng trong sai số thay vì khớp tuyệt đối. Smoke khác nền tảng dùng
`--allow-numeric-drift`; chế độ này vẫn yêu cầu mask giống nhau và sai số nằm
trong ngưỡng chẩn đoán, không thay công thức tìm kiếm. Xem báo cáo PostgreSQL.
