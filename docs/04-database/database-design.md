# Thiết kế CSDL: hiện hành và hướng mở rộng

Nguồn xác định cấu trúc đang chạy là
[migration 001](../../database/migrations/001_initial.sql),
[migration 002](../../database/migrations/002_hybrid_search.sql) và
[migration 003](../../database/migrations/003_hnsw_only.sql).
Phương án hai bảng ban đầu đã được thay thế; không dùng nó để viết SQL mới.

## Bảy bảng trong schema `cbvr`

| Bảng | Khóa chính | Mục đích |
| --- | --- | --- |
| `schema_migrations` | `version` | Ghi phiên bản schema |
| `catalogs` | `catalog_id` | Snapshot, phiên bản extractor, profile chuẩn hóa |
| `videos` | `(catalog_id, video_id)` | Định danh file và thông tin giải mã |
| `feature_groups` | `(catalog_id, video_id, group_code)` | Sáu vector float64 + mask + chất lượng |
| `active_catalog` | `singleton` | Con trỏ snapshot được công bố |
| `search_group_vectors` | `(catalog_id, video_id, group_code)` | Vector float32 dẫn xuất cho sáu chỉ mục HNSW |
| `search_runtime_config` | `catalog_id` | $M$, `ef_search` và số đo kiểm chứng từng catalog |

Vector gốc và vector ANN không có cùng vai trò: bản gốc giữ độ chính xác phép đo,
bản ANN dùng tìm ứng viên và có thể dựng lại. Video, ảnh/log trung gian không lưu
dưới dạng BLOB trong DB; chúng nằm trong `data/` và `outputs/`.

PK/FK dùng B-tree để định danh, JOIN và bảo đảm quan hệ. B-tree **không** tìm lân cận
vector 324 chiều. HNSW dùng khoảng cách vector từng nhóm để giảm ứng viên; bước
rerank dùng mask và công thức gốc. Xem [cơ chế truy hồi](../05-similarity-search/runtime-search.md).

## Chuẩn hóa: không khẳng định quá mức

Runtime hiện tại chưa đạt toàn bộ thiết kế BCNF đích. Ví dụ trong `feature_groups`,
`group_code → dimension` nhưng `group_code` không phải siêu khóa của bảng.
Ràng buộc CHECK giữ số chiều đúng, nhưng không làm phụ thuộc này trở thành BCNF.
Profile/quality dạng JSONB cũng cần xét theo cấu trúc nghiệp vụ khi phân rã,
không thể chỉ nhìn PK mà kết luận mọi bảng đều BCNF.

[Thiết kế BCNF đích](bcnf-vector-schema.md) phân rã định nghĩa nhóm, phiên bản extractor,
profile và kết quả trích. Đây là kế hoạch migration tiếp theo; không tạo thêm bảng
chỉ trong tài liệu rồi coi như đã chạy. Điều kiện nghiệm thu gồm migration,
đối chiếu vector/mask/profile và Top-5 cũ–mới, thử rollback.

## Video mới và khả năng mở rộng

- Query MP4 mới: trích A–F, dùng profile của kho để tìm; không tự thêm vào catalog,
  không cần biết trước nhãn hành động.
- Thêm video vào kho: cập nhật sáu export cùng tập ID, kiểm chứng, công bố snapshot
  mới bằng `build_index.py --force`, đo lại và restart API. Chưa có incremental
  ingestion hoặc trang quản trị thêm video.
- Đổi extractor: trích lại dữ liệu tương thích; không trộn vector khác hợp đồng.
- Đổi profile: dựng lại dữ liệu dẫn xuất/hiệu chỉnh; không nhất thiết giải mã lại video.
- Snapshot gốc cũ được giữ; bảng ANN hiện chỉ giữ snapshot đang công bố.

[Lý do chọn PostgreSQL, giao dịch, sao lưu và vận hành](postgres-runtime.md).
