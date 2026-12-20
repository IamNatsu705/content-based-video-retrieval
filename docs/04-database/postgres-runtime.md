# PostgreSQL và kế hoạch mở rộng hệ thống

> Schema bên dưới là runtime tối giản đang chạy. Thiết kế đích chuẩn hóa BCNF,
> chỉ mục B-tree/HNSW và hai luồng xử lý video mới nằm tại
> [thiết kế BCNF cho truy hồi vector](bcnf-vector-schema.md). Thiết kế đích chỉ
> được coi là đã triển khai sau khi có migration và đối chiếu Top-5 cũ--mới.

PostgreSQL là **CSDL duy nhất của runtime**. API, CLI và benchmark đều đọc qua
`postgres_repository.py`, dùng `DATABASE_URL`; không có fallback sang CSDL nhúng.
Quyết định ưu tiên nhu cầu nhiều người dùng, nhiều tiến trình và quản trị dữ liệu
lâu dài, thay vì chỉ tối giản việc chạy demo 599 video trên một máy.

## Vì sao chọn PostgreSQL

| Lựa chọn | Đánh giá theo hướng phát triển | Quyết định |
| --- | --- | --- |
| PostgreSQL | Quan hệ video–đặc trưng, giao dịch, constraint; array cho vector gốc, JSONB cho chất lượng; pgvector cho ANN | Chọn làm nguồn dữ liệu chung của các tiến trình |
| SQLite | Tối giản cho ứng dụng cục bộ nhưng không phải kiến trúc máy chủ CSDL mà dự án muốn phát triển | Loại khỏi runtime theo yêu cầu; không giữ làm backend tùy chọn |
| MySQL | Có thể đáp ứng phần quan hệ và giao dịch | Không có lý do phải chuyển thêm hệ sinh thái khi dự án đã có psycopg, migration và hướng pgvector |
| MongoDB | Thuận tiện với tài liệu có cấu trúc linh hoạt | Sáu nhóm có số chiều cố định, cần ràng buộc quan hệ; chưa có nhu cầu nổi trội cho kho tài liệu |
| Vector DB riêng | Có ích cho truy hồi vector quy mô lớn | Chưa muốn vận hành thêm một nguồn dữ liệu, đồng bộ với metadata; pgvector là phương án thử trước |

Đây là quyết định kiến trúc, không phải tuyên bố PostgreSQL nhanh hơn mọi DB ở
mọi quy mô. Truy hồi hiện tính NumPy trong RAM; chuyển kho lưu không tự giảm độ
phức tạp O(N×D). PostgreSQL giải quyết lưu trữ/chia sẻ/giao dịch, còn tăng tốc
retrieval phải đo riêng. Snapshot nhất quán được đọc bằng Repeatable Read.
[Tài liệu PostgreSQL 16](https://www.postgresql.org/docs/16/transaction-iso.html).

## Schema thực tế

Migration `database/migrations/001_initial.sql` tạo namespace riêng `cbvr`, không
xóa hoặc thay bảng của ứng dụng khác trong `public`. Migration 002 bổ sung hai
bảng dẫn xuất/cấu hình tìm kiếm: tổng cộng **bảy bảng**, xem
[khóa và vai trò từng bảng](database-design.md).

```text
schema_migrations           phiên bản cấu trúc
catalogs                    catalog_id, extractor_version, profile_json, created_at
  │ 1
  ├──── N videos            PK (catalog_id, video_id)
  │          │ 1
  │          └── 6 feature_groups
  │                  PK (catalog_id, video_id, group_code)
  │                  FK (catalog_id, video_id) → videos
  └──── active_catalog      một con trỏ tới phiên bản kho đang được công bố
search_group_vectors        vector ANN, FK tới feature_groups; sáu HNSW A–F
search_runtime_config       M, ef_search và số đo cho mỗi catalog
```

| Thành phần | Kiểu và nội dung | Lý do |
| --- | --- | --- |
| catalogs | UUID, timestamp, số video, extractor_version, profile_id, profile_json JSONB | Một phiên bản dữ liệu gắn đúng profile của nó; không trộn chuẩn hóa của lần nhập khác |
| videos | ID tương đối, frame_count, pair_count, fps, height, width | Quản trị nguồn và tìm file; ID/tên hành động không vào công thức điểm |
| feature_groups.vector | double precision[] theo A16/B120/C24/D84/E48/F32 | Bảo toàn float64 của NumPy/export; dễ đọc bằng SQL, không ép về float32 chỉ để có index |
| feature_groups.valid | boolean[] cùng số chiều | Tách phép đo thiếu khỏi số 0 hợp lệ |
| quality_json và count/ratio | JSONB, integer, double precision | Chẩn đoán chi tiết và điều kiện đủ quan sát tách khỏi giá trị nội dung |
| active_catalog | Một hàng singleton, FK tới catalogs | Công bố kho mới nguyên tử mà không xóa kho trước |

SQL kiểm tra dimension theo nhóm, số phần tử vector/mask, mảng một chiều bắt đầu
từ 1, không phần tử NULL, không NaN/Infinity, count ≥0, ratio trong [0,1], FPS >0,
pair_count=frame_count−1. PK/FK ngăn trùng hoặc bản ghi mồ côi. Loader kiểm tra thêm
đủ sáu nhóm/video, số lượng, thứ tự ID và profile tương thích trước khi tính điểm.

Ví dụ kiểm tra bước lưu đặc trưng ngay bằng SQL, không cần xem toàn vector dài:

```sql
SELECT f.group_code, f.dimension, f.vector[1:3] AS first_values,
       f.valid[1:3] AS first_validity, f.observation_count, f.observation_ratio
FROM cbvr.feature_groups f
JOIN cbvr.active_catalog a USING (catalog_id)
WHERE f.video_id = 'data/raw/boxing/person01_boxing_d1.mp4'
ORDER BY f.group_code;
```

Các snapshot được coi là bất biến theo quy ước importer; chưa có trigger cấm mọi
lệnh UPDATE thủ công. Vì vậy nên tách tài khoản builder và tài khoản API chỉ đọc
khi triển khai nhiều người. ID vẫn là đường dẫn tương đối, chưa phải SHA-256;
`af-contract-v1` là phiên bản hợp đồng, không phải hash byte source hay commit.

## Nhập dữ liệu mà không làm hỏng kho đang dùng

1. Đọc sáu JSONL gốc, xác minh cấu trúc và fit profile từ nội dung, không dùng nhãn.
2. Mở giao dịch, lấy advisory lock để hai builder không cùng công bố kho.
3. Tạo UUID catalog mới; dùng PostgreSQL COPY nhập video và sáu nhóm trong cùng
   giao dịch. COPY phục vụ nhập theo lô, không giữ giao dịch trong lúc decode video.
4. Chỉ sau khi tất cả hàng qua constraint mới cập nhật `active_catalog` và commit.
5. Nếu bất kỳ bước nào lỗi, rollback cả snapshot mới; kho trước vẫn còn được dùng.
6. Mặc định từ chối nếu đã có kho active. `--force` nghĩa là công bố phiên bản mới,
   **không phải xóa hay ghi đè các hàng của phiên bản cũ**.

COPY vẫn thuộc giao dịch và có thể rollback theo
[tài liệu psycopg](https://www.psycopg.org/psycopg3/docs/basic/copy.html).
Lần nhập hiện tại có 599 video và 3.594 nhóm. `verify_postgres.py` đối chiếu toàn
bộ vector, mask, quality, profile với JSONL và cả 599 kết quả truy vấn.

API giữ snapshot trong RAM. Sau khi công bố kho mới, khởi động lại các API worker
để nạp; không tự reload giữa một truy vấn. `/health` kiểm tra DB và báo catalog
active, còn worker đang chạy có thể vẫn giữ snapshot trước đến khi restart.
Tự đồng bộ cache theo catalog_id là bước cần thêm khi chạy nhiều worker lâu dài.

## Chạy và sao lưu

Docker Compose dùng image PostgreSQL 16 có pgvector, volume dữ liệu riêng,
healthcheck và chỉ publish cổng DB/API trên `127.0.0.1`. Migration 002 bật extension,
tạo sáu HNSW theo A–F và bảng cấu hình hiệu chỉnh. PostgreSQL không có extension
`vector` không còn đáp ứng schema phiên bản 3. Migration 003 bỏ lựa chọn
exact/HNSW trong runtime; DB hiện có cần chạy `scripts/migrate_database.py`.

Mỗi lần công bố catalog, builder dựng lại tối đa sáu vector ANN cho từng video,
chỉ ghi nhóm qua quality gate. Bảng dẫn xuất chỉ giữ catalog active; snapshot A–F
float64 cũ vẫn được giữ để có thể dựng lại chỉ mục khi cần phục hồi. Việc xóa vector dẫn xuất cũ, ghi vector mới và
đổi `active_catalog` nằm cùng transaction nên reader không thấy trạng thái nửa cũ
nửa mới.

Xem [hướng dẫn demo](../07-demo/demo-guide.md) để tạo `.env`, khởi động DB, nhập kho
và chạy API. Không đưa mật khẩu/DSN vào mã nguồn, báo cáo hoặc ảnh chụp.
`.dockerignore` loại `.env`, dữ liệu và môi trường local khỏi build image.

Sao lưu bằng `pg_dump` của cùng major version, ví dụ trong container:

```powershell
docker compose exec -T db pg_dump -U cbvr -d cbvr -Fc -f /tmp/cbvr-backup.dump
docker compose cp db:/tmp/cbvr-backup.dump outputs/cbvr-backup.dump
```

Sao lưu cả `data/raw/` và export gốc: dump DB không chứa video. Không chạy
`docker compose down -v` khi muốn giữ dữ liệu. Các snapshot cũ tiêu tốn dung lượng;
chưa tự động xóa. Chỉ dọn theo chính sách lưu giữ sau khi đã có backup và xác định
snapshot không còn được worker nào sử dụng.

Khôi phục catalog cũ cần dựng lại `search_group_vectors` từ vector gốc và profile
của catalog đó, rồi cập nhật `active_catalog` trong cùng transaction và restart
worker. Chỉ đổi con trỏ sẽ để HNSW của catalog cũ rỗng. Chưa có lệnh rollback
công khai; thao tác phục hồi cần được kiểm chứng trên DB thử nghiệm.

## Lộ trình tăng quy mô có điều kiện

| Khi phát sinh | Thay đổi | Bằng chứng cần có |
| --- | --- | --- |
| Nhiều worker và cập nhật kho thường xuyên | Phát hiện catalog_id mới, chuẩn bị snapshot rồi đổi atomically trong mỗi worker | Query không trộn phiên bản; đo thời gian reload và bộ nhớ kép |
| Kho tăng hoặc profile đổi | Chạy lại bộ đối chiếu HNSW với exact và điều chỉnh M, ef_search theo số đo | Ghi Recall@5, Top-5 agreement và p95 toàn luồng |
| Nhiều upload đồng thời | Giới hạn decode/flow bằng semaphore theo worker; khi cần thêm hàng đợi riêng | Độ trễ khi tải cao, giới hạn CPU/RAM và xử lý lỗi |
| Nhiều máy phục vụ media | Kho object/file dùng chung, ID media ổn định | Quyền truy cập và khả năng tìm lại video sau chuyển nơi lưu |
| Triển khai ngoài máy local | Role API SELECT-only, role importer riêng, TLS, secret management, xác thực và backup/restore được diễn tập | Kiểm thử quyền, tải và phục hồi |

Không đưa mask theo cặp trực tiếp vào một index L2 cố định rồi gọi kết quả là
exact. pgvector hỗ trợ tìm chính xác lẫn gần đúng; index gần đúng có đánh đổi recall.
[Tài liệu pgvector](https://github.com/pgvector/pgvector#indexing).

Việc chuyển lần này xóa adapter SQLite khỏi mã runtime. File DB nhúng cũ được giữ
nguyên như dữ liệu hồi phục cục bộ, không được đọc bởi ứng dụng và không dùng làm
nguồn nhập PostgreSQL; nguồn nhập là sáu export đã kiểm chứng.
