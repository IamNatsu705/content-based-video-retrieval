# Mục lục tài liệu

Để nắm nhanh kiến trúc, luồng xử lý và kết quả, đọc [báo cáo tổng quan hệ thống](system-overview.md).

Nếu mới tham gia, đọc [README gốc](../README.md),
[demo guide](07-demo/demo-guide.md), rồi phần nhiệm vụ của mình bên dưới.
Mốc rà soát tài liệu: 25/11/2026. Schema SQL và code là bằng chứng triển khai;
tài liệu kế hoạch không đồng nghĩa với tính năng đã có.

## Đọc theo vai trò

| Nhu cầu | Tài liệu |
| --- | --- |
| Hiểu đề tài | [Đề bài](00-source-documents/assignment.md), [dataset](01-dataset/dataset-specification.md), [đặc tả A–F](02-features/feature-specification.md) |
| Làm extractor | [Triển khai](03-feature-extraction/implementation.md), [sai khác đã biết](03-feature-extraction/implementation-conformance-notes.md), tài liệu A–F trong phần 03 |
| Làm database | [Bảy bảng hiện hành](04-database/database-design.md), [PostgreSQL và vận hành](04-database/postgres-runtime.md) |
| Làm tìm kiếm | [Công thức runtime](05-similarity-search/runtime-search.md), [quyết định thiết kế](05-similarity-search/search-design.md) |
| Làm kiểm thử/đánh giá | [Tổng quan đánh giá](06-evaluation/evaluation.md), [PostgreSQL](06-evaluation/postgres-validation.md), [HNSW](06-evaluation/hybrid-search-evaluation.md) |
| Demo/viết báo cáo | [Demo](07-demo/demo-guide.md), [minh chứng trung gian](07-demo/intermediate-evidence-guide.md), [đối chiếu đề bài](07-demo/assignment-completion.md) |
| Gửi thay đổi | [CONTRIBUTING](../CONTRIBUTING.md), [danh mục scripts](../scripts/README.md), [việc còn lại](maintenance.md) |

## Trạng thái tài liệu

- **Hiện hành:** overview triển khai, database-design, postgres-runtime, runtime-search,
  demo guide; mô tả source/migration hiện có.
- **Thiết kế đích:** [schema BCNF](04-database/bcnf-vector-schema.md) và
  [checkpoint/resume toàn kho](03-feature-extraction/extraction-storage-strategy.md).
  Những phần chưa có migration/code được ghi rõ, không dùng để mô tả demo như đã hoàn thành.
- **Kết quả có ngày chạy:** toàn bộ phần 06. Giữ protocol và số đo gốc;
  báo cáo A–F độc lập không cùng giao thức với runtime có mask/quality gate.
- **Lịch sử/đối chứng:** runtime-validation (trước PostgreSQL), similarity-scenarios,
  weighted-similarity, video-pair-similarity-comparison, visual-demo và
  [đánh giá ZIP bên ngoài](07-demo/source-zip-assessment.md).
  Viewer log cổng 8001 không phải UI upload hiện hành cổng 8000.

## Tài liệu và artifact không nằm trong Git

PDF riêng tư được mô tả ở [quy ước tài liệu nguồn](00-source-documents/README.md).
Các đường dẫn `outputs/...` trong báo cáo là artifact cục bộ, chỉ có sau khi nhận
gói minh chứng hoặc chạy lại script, không phải file có sẵn trên GitHub.
Không sửa số liệu báo cáo cũ chỉ vì artifact chưa có trên máy mới.
