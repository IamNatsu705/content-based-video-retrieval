# Tái sinh toàn bộ output bằng code hiện tại — 25/11/2026

## Phạm vi

Toàn bộ sáu nhóm A–F được trích lại từ 599 video trong `data/raw/` vào một thư mục
phiên bản mới. Chỉ sau khi kiểm tra đầy đủ, các JSONL và log mới được sao chép sang
`outputs/extracted-features/` và `outputs/intermediate-results/feature-*/extraction-all.log`.
Bộ cũ được giữ tại `outputs/extracted-features-archive-before-20261125/`.
Đợt dọn ngày 17/12/2026 đã xóa bản sao `outputs/extracted-features-rerun-20261125/`
sau khi xác nhận cả sáu JSONL giống từng byte với bộ hiện hành và sáu log trích xuất
giống bản trong `outputs/intermediate-results/feature-*/extraction-all.log`.

Việc tạo thư mục phiên bản trước khi cập nhật canonical tránh trạng thái A đã mới nhưng B–F
vẫn cũ nếu tiến trình bị dừng giữa chừng.

## Kết quả trích toàn bộ

| Nhóm | Số chiều | Hoàn tất | Thất bại | Thời gian tường |
|---|---:|---:|---:|---:|
| A | 16 | 599 | 0 | 677,850 giây |
| B | 120 | 599 | 0 | 182,677 giây |
| C | 24 | 599 | 0 | 175,047 giây |
| D | 84 | 599 | 0 | 181,114 giây |
| E | 48 | 599 | 0 | 51,249 giây |
| F | 32 | 599 | 0 | 55,960 giây |

B–F dùng bốn worker vì mỗi video được xử lý độc lập. A dùng một tiến trình do CLI A chưa
có chế độ worker. Các ca coverage thấp vẫn có bản ghi và quality metadata; chúng không bị
loại âm thầm hoặc biến thành giá trị 0 được coi là hợp lệ.

## Kiểm tra trước và sau cập nhật

Mỗi nhóm được kiểm tra đủ 599 khóa duy nhất, đúng số chiều và toàn bộ vector hữu hạn.
So sánh bộ cũ–mới, bỏ qua duy nhất `elapsed_seconds`, cho kết quả:

- 599/599 vector mỗi nhóm giống tuyệt đối;
- 599/599 `named_values`, input metadata và quality metadata giống tuyệt đối;
- sai khác vector lớn nhất của cả sáu nhóm bằng `0,0`;
- canonical sau khi sao chép có SHA-256 giống đúng bộ version mới.

Báo cáo máy đọc nằm tại:

- `outputs/evaluation/feature-export-comparison-20261125.json`;
- `outputs/evaluation/canonical-promotion-check-20261125.json`.

Do nội dung vector/mask/quality không đổi, không công bố thêm một catalog PostgreSQL trùng
lặp. Catalog hiện hành được đối chiếu lại với JSONL mới: 599 video, 3.594 hàng đặc trưng,
profile khớp tuyệt đối và 599/599 truy vấn cho kết quả giống nhau.

## Kiểm chứng truy hồi sau cập nhật

Benchmark cross-person năm fold sau khi cập nhật:

- query: 599; được phục vụ: 558; đủ Top-5: 558;
- Precision@5: **0,8010016694**;
- mAP@5: **0,7690372844**;
- kỳ vọng ngẫu nhiên Precision@5: **0,1666666667**;
- median xếp hạng RAM: **1,2765 ms**, p95: **2,8113 ms**.

Smoke HTTP xác nhận query đổi tên tìm lại bản gốc hạng 1 với similarity 1,0; ca ít dữ liệu
bị từ chối đúng; vector/mask trích lại khớp PostgreSQL. 72 ảnh sáu bước nằm trong
`outputs/evaluation/report-evidence-current/`; ảnh chẩn đoán A–F và manifest code nằm trong
`outputs/intermediate-results/report-pack-current/`.

## Kiểm thử

`python -m unittest discover -s tests -v` chạy 67 test và đạt; sáu test tích hợp cần biến
môi trường/DB test riêng được skip có thông báo. `compileall` hoàn tất không lỗi.

Các thư mục dưới `outputs/` bị Git bỏ qua vì có thể tái sinh. Khi nộp báo cáo cần đóng gói
các output được dẫn ở trên, không chỉ commit tài liệu Markdown.
