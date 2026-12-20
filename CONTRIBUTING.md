# Làm việc cùng nhóm

Đọc [README](README.md) để cài đặt; đọc [mục lục docs](docs/README.md) để phân biệt
đặc tả, mã hiện hành, kết quả lịch sử và kế hoạch chưa triển khai.

## Quy tắc thay đổi

1. Tạo nhánh riêng, thay đổi theo một mục tiêu rõ ràng, mô tả lý do trong PR.
2. Không dùng nhãn/tên file/person ID làm đặc trưng hoặc quyết định điểm retrieval.
   Các trường đó chỉ dùng định danh, hiển thị, chia tập và đánh giá.
3. Không đổi công thức A–F, thứ tự chiều, mask hay tiền xử lý mà chỉ sửa README.
   Phải có test, cập nhật đặc tả triển khai, đánh giá lại và minh chứng trung gian.
4. Thay schema mới bằng migration tiếp theo; giữ migration cũ cho khả năng dựng DB.
   Importer hiện chạy lại SQL idempotent nên migration phải an toàn khi gọi lại.
5. Không tự bật ANN chỉ dựa vào tốc độ: đo Top-5 agreement/Recall@5 so với exact,
   ghi cấu hình, quy mô và p95. Không coi recall đo trên mẫu là bảo đảm cho query mới.
6. Giữ kết quả nghiên cứu có ngày/protocol; khi thay thuật toán, đánh dấu báo cáo cũ
   là lịch sử thay vì đổi số liệu của một lần chạy đã xảy ra.

## Kiểm thử trước khi tạo PR

Từ repo root với môi trường Python đã kích hoạt:

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python scripts/check_repository.py
python -m compileall -q src scripts tests
node --check src/cbvr/api/search_static/app.js
node --check src/cbvr/api/visual_demo_static/app.js
git diff --check
```

Unit test không cần PostgreSQL hay dataset riêng. Test clip thật tự chạy nếu file
KTH có trên máy; nếu không, skip rõ ràng. Không cài pytest chỉ để chạy unittest.

Test PostgreSQL **có ghi dữ liệu**: tạo DB trống riêng tên kết thúc `_test`, đặt
`CBVR_TEST_DATABASE_URL` đến DB đó rồi chạy unittest. Không trỏ biến này vào DB
demo/production. Không đưa DSN thật vào lệnh chia sẻ, log, screenshot hay PR.
Test giải thích/query dùng DB demo **chỉ đọc** được bật bằng `CBVR_INTEGRATION_TESTS=1`;
cần dataset và snapshot tương ứng. Xóa các biến opt-in khỏi phiên shell khi chạy xong.

Khi thay dữ liệu hoặc retrieval, chạy thêm `scripts/verify_postgres.py`,
`scripts/benchmark_runtime.py` và smoke API theo [demo guide](docs/07-demo/demo-guide.md).
Không gộp thời gian trích query mới với thời gian chấm điểm vector.

## Dữ liệu chia sẻ ngoài Git

- Dataset theo cấu trúc `data/raw/`; ghi nguồn và quyền sử dụng, không tự đẩy video lên GitHub.
- Sáu JSONL phải cùng phiên bản extractor và cùng tập video. Kèm manifest/hash và
  môi trường tạo khi bàn giao; không lẫn bộ cũ/mới.
- Log/ảnh ở `outputs/` tạo theo [hướng dẫn minh chứng](docs/07-demo/intermediate-evidence-guide.md).
  Gửi thành gói riêng trong kênh của nhóm, không thêm output hàng loạt vào Git.
- PDF nguồn có tên/mã sinh viên không nằm trong bản chia sẻ. Đặc tả Markdown đã có
  trong `docs/`; không cần PDF để khởi chạy source.

## Checklist trước khi push GitHub

```powershell
git status --short
git diff --stat
git diff --cached --stat
python scripts/check_repository.py
git ls-files -- docs/00-source-documents/bao-cao-csdldpt.pdf
git log --all --oneline -- docs/00-source-documents/bao-cao-csdldpt.pdf
python scripts/check_repository.py --history-ref HEAD
```

Lệnh `git ls-files` của PDF phải không có kết quả. Nếu `git log` vẫn có commit,
PDF còn trong lịch sử: **chưa nên công khai repository**. Bỏ theo dõi không xóa
lịch sử. Tùy chọn `--history-ref HEAD` kiểm tra tên file trong lịch sử nhánh hiện tại
theo quy tắc ignore hiện hành; không quét nội dung secret hay toàn bộ nhánh/tag.
Trước khi public repository hiện có, cần kiểm tra cả các nhánh/tag còn được giữ.
Nhóm cần quyết định tạo repo công khai mới từ bản source sạch hoặc làm
sạch lịch sử có phối hợp/backup. Không tự force-push lịch sử đang dùng chung.

Kiểm tra phần stage trước khi commit, đặc biệt `.env`, khóa, dump DB, video, ZIP,
`tmp/` và báo cáo riêng tư. Nếu secret từng bị commit, thay/revoke secret; ignore
không vô hiệu hóa secret cũ. Công cụ kiểm tra repo chỉ là lớp bảo vệ cơ bản,
không phải kiểm toán bảo mật hay kiểm tra toàn bộ lịch sử.

Không mặc định mọi thành viên chạy cùng hệ điều hành. Dùng đường dẫn tương đối,
UTF-8 và các quy tắc trong `.editorconfig`/`.gitattributes`. Không commit `.venv/`
hoặc cấu hình IDE cá nhân. Chưa có giấy phép mã nguồn được nhóm thống nhất;
không tự gắn MIT/Apache hoặc tái cấp quyền cho tài liệu/dataset bên ngoài.
