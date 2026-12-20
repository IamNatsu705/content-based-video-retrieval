# Rà soát repository và việc còn lại

## Dọn file cục bộ — 17/12/2026

- Xóa `tmp/`: môi trường Python rà soát riêng, checkout phụ, source ngoài và kết quả tạm.
- Xóa SQLite cũ `database/cbvr.sqlite3`; runtime hiện hành dùng PostgreSQL.
- Xóa ảnh kiểm tra PDF trong `outputs/pdf-audit/` và video thử `outputs/visual-demo-probe.webm`.
- Xóa `outputs/extracted-features-rerun-20261125/` sau khi đối chiếu sáu JSONL và sáu log
  với bản hiện hành; dọn cache Python trong mã nguồn, scripts và tests.
- Bỏ đoạn mô tả MP4 bị lặp trong README. Giữ dữ liệu, export hiện hành, bản lưu export cũ,
  kết quả đánh giá, ảnh báo cáo, môi trường `.venv`, cấu hình và toàn bộ migration/test.

Giải phóng khoảng 513 MiB, chưa tính cache Python. Đối chiếu SHA-256 xác nhận dữ liệu,
export hiện hành, kết quả trung gian/đánh giá/tìm kiếm và tài sản báo cáo không thay đổi.

### Dọn bổ sung cùng ngày

- Xóa ba file trong `outputs/evaluation/weighted-similarity-rerun-20261125/` sau khi
  xác nhận SHA-256 giống bản trong `outputs/evaluation/weighted-similarity/`.
- Xóa 22 ảnh `low-coverage-*.png` trong `outputs/report-archive/section-3-4/` sau khi
  đối chiếu với ảnh gốc ở `outputs/evaluation/report-evidence-current/` và
  `outputs/intermediate-results/report-pack-current/`. Giữ sơ đồ lưu trữ còn lại.
- Xóa 140 video WebM cache trong `outputs/visual-demo/search-webm-cache/` và
  `outputs/visual-demo/webm-cache/`; mỗi file đều có MP4 gốc trong `data/raw/`.
  API và viewer tự tạo lại cache khi phát video, nên lần phát đầu có thể chậm hơn.
- Xóa các thư mục vừa trở thành rỗng và thư mục cũ `src/cbvr/evaluation/` vốn không có file.

Đợt bổ sung xóa 165 file, giải phóng 57,97 MiB. Giữ toàn bộ mã nguồn, test, migration,
tài liệu và dữ liệu gốc; các công cụ nghiên cứu vẫn dùng để tái lập số liệu báo cáo.

## Phạm vi rà soát trước đó

Mốc rà soát: 25/11/2026. Mục tiêu là bản source/tài liệu để nhóm đọc và phát triển,
không phải chứng nhận production hoặc kiểm toán bảo mật đầy đủ.

## Đã dọn và lý do

- Viết lại README theo luồng clone → nhận dữ liệu → trích sáu export → nhập DB → web.
  Trước đó thiếu bước tạo đúng tên JSONL nên máy mới không thể làm theo trọn vẹn.
- Bổ sung mục lục tài liệu, danh mục scripts, quy trình PR/test và kiểm tra repo tự động.
- Thay mô tả hai bảng cũ bằng bảy bảng hiện hành; phân biệt rõ BCNF đích với runtime,
  CLI/API HNSW với exact đối chiếu ngoại tuyến, viewer log với UI tìm kiếm mới.
- Sửa mô tả sai “chưa tích hợp/chưa nhập PostgreSQL”; giữ số liệu cũ có nhãn lịch sử.
  Sửa báo cáo HNSW: mỗi query đo exact trước hybrid, không đảo thứ tự đo.
- Chuyển liên kết tới output bị ignore thành đường dẫn artifact có chỉ dẫn tái tạo.
  Không giả vờ ảnh/log sẽ có sẵn khi clone GitHub.
- Bổ sung ignore cho tmp, tài liệu nguồn riêng tư, video/ZIP/dump/khóa, cache và IDE.
  Giảm Docker build context để không mang docs/PDF/tests/dữ liệu riêng vào image.
- Bỏ dependency Python `pgvector` vì mã dùng SQL trực tiếp; extension PostgreSQL
  vẫn bắt buộc và do image DB cung cấp. Bỏ pytest vì test dùng unittest.
  Giữ phiên bản bộ tính toán hiện tại; chặn major version ngoài dải đã lựa chọn
  cho các gói còn lại. Đây chưa phải lockfile transitive/reproducibility tuyệt đối.
- Bỏ biến môi trường APP_ENV/API_HOST/API_PORT không được code đọc; giữ cấu hình
  có hiệu lực. Thêm quy ước UTF-8/line ending cho nhóm Windows/Linux.
- Xóa hai `.gitkeep` dư trong thư mục đã có nội dung và package evaluation rỗng.
  Các bản cũ khôi phục được từ Git. Không xóa video, output, export hay file tạm cục bộ.
- Bỏ PDF riêng tư khỏi Git index, giữ file trên máy. PDF vẫn có trong commit cũ
  `11ca1a2`: cần thống nhất cách xử lý lịch sử trước khi công khai repository.
- Sửa import viewer thí nghiệm: không còn tự đọc log riêng tư khi import module.
  Lỗi này chỉ lộ ra ở bản source sạch không có `outputs/`; thêm hai test hồi quy.
- Renderer báo cáo mặc định ghi vào `outputs/`, tránh vô tình ghi đè tài liệu
  lịch sử trong `docs/` hoặc tạo lại link GitHub trỏ tới file bị ignore.

Các script nghiên cứu không bị xóa: chúng tái tạo đối chứng, có test sử dụng và
giải thích vì sao chọn thuật toán hiện tại. Migrations cũng không phải file thừa.

## Kiểm chứng

Các lệnh lặp lại được ở [CONTRIBUTING](../CONTRIBUTING.md). Chạy kiểm tra repo
không cần dataset; test PostgreSQL có ghi phải dùng DB riêng. Báo cáo kiểm thử lần
dọn này không thay thế số liệu đánh giá chất lượng trong phần 06.

## Việc cần xử lý trước triển khai công khai

| Mức ưu tiên | Công việc / lý do |
| --- | --- |
| Trước public GitHub | Xử lý PDF trong lịch sử theo quyết định của nhóm; rà quyền chia sẻ dataset/source ngoài và secret lịch sử |
| Tính nhất quán | API nạp catalog/profile và search runtime config cùng snapshot; khi publish catalog mới cần restart worker để dùng snapshot mới |
| Nhiều worker | Media transcode dùng tên tạm chung nhưng khóa chỉ trong từng tiến trình; cần tên tạm riêng hoặc khóa liên tiến trình trước tăng tải |
| Hiệu chỉnh ANN | Thêm warm-up/đảo thứ tự, thử query mới và kiểm tra timing hữu hạn; không xem benchmark catalog là bảo đảm recall |
| Nhiều người dùng | Xác thực, TLS, rate limit, timeout decode, giới hạn frame/kích thước, hàng đợi và load test |
| CSDL | Migration chuẩn hóa BCNF; role API chỉ đọc, builder riêng; backup/restore có diễn tập |
| Cập nhật kho | Tự reload snapshot an toàn; hiện cần restart API sau publish/config change |
| Đánh giá | Tập kiểm thử mới, query ngoài miền, nghiệm thu tương tác UI trực tiếp và thử kho lớn hơn |
| Tái lập môi trường | Khóa dependency transitive/image digest sau khi nhóm thống nhất môi trường; không tự nâng extractor chỉ để dùng gói mới nhất |

Không thay công thức A–F, không chạy lại toàn bộ trích xuất, không công bố catalog
mới, không chuyển chiến lược DB và không push/force-push trong đợt dọn repository.
