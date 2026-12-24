# Danh mục lệnh

Thử nghiệm Yêu cầu 4: `evaluate_query_scenarios.py` tạo chín MP4 có nguồn rõ ràng
và đo đường upload HTTP; `render_query_scenarios.py` dựng ảnh từ response thật,
chép JSON kết quả gọn vào tài sản báo cáo. Xem [cách chuẩn bị và tái lập](../docs/06-evaluation/query-scenarios.md).
`analyze_query_failures.py` phân tích điều kiện chất lượng của 41 ca bị từ chối
trên năm fold tách người và dựng ảnh ba ví dụ lỗi.

Chạy từ repo root với `PYTHONPATH=src`. Các CLI có tham số hỗ trợ `--help`;
`verify_postgres.py` chạy kiểm chứng trực tiếp, không có parser `--help`.

## Luồng hiện hành

| Script | Input → output / vai trò |
| --- | --- |
| `extract_feature_a.py` … `extract_feature_f.py` | File/thư mục MP4 → JSONL từng nhóm, log, ảnh tùy chọn |
| `extract_features.py` | Một MP4 → sáu vector và quality trong JSON; dùng pipeline tích hợp |
| `visualize_preprocessing.py` | Một video → MP4/PNG riêng cho ảnh xám, mask/hộp người và optical flow; không cần DB |
| `build_index.py` | Sáu JSONL → snapshot PostgreSQL + dữ liệu ANN; `--force` công bố phiên bản mới |
| `run_search.py` | Catalog ID hoặc MP4 mới → Top-5 HNSW và xếp hạng lại A–F |
| `migrate_database.py` | Nâng schema PostgreSQL hiện có, không dựng lại catalog |
| `verify_postgres.py` | So toàn bộ DB với export và kết quả exact; cần cả DB lẫn JSONL |
| `benchmark_runtime.py` | Độ trễ exact và đánh giá person-fold; đọc DB, không công bố catalog |
| `calibrate_hybrid_search.py` | So nhiều mức ứng viên HNSW với exact ngoại tuyến; `--persist-limit` lưu tham số đã đo |
| `smoke_test_runtime.py` | Gọi API đang chạy, lưu kết quả/ảnh; cần dataset và DB tương ứng |
| `generate_intermediate_evidence.py` | Tạo gói ảnh/log/manifest hash để giải thích các bước |
| `compare_feature_exports.py` | So hai bộ export để phát hiện thay đổi vector/schema |
| `check_repository.py` | Kiểm tra file sẽ chia sẻ, link Markdown/ảnh HTML nội bộ; `--history-ref HEAD` kiểm tra thêm tên file trong lịch sử; không cần DB |

Lệnh cụ thể ở [demo guide](../docs/07-demo/demo-guide.md) và
[hướng dẫn minh chứng](../docs/07-demo/intermediate-evidence-guide.md).
Các script trích xuất có thể ghi đè đường dẫn output đã chọn: dùng thư mục riêng
khi so sánh phiên bản, kiểm chứng xong mới bàn giao làm export chuẩn.

## Nghiên cứu/đối chứng, không phải runtime chính

| Script | Vì sao vẫn giữ |
| --- | --- |
| `evaluate_feature_a.py` … `evaluate_feature_f.py` | Tái tạo đánh giá riêng từng nhóm, giải thích giá trị đặc trưng |
| `evaluate_similarity_scenarios.py` | So các công thức khoảng cách; protocol lịch sử |
| `evaluate_weighted_similarity.py` | Thử nghiệm trọng số với điều kiện đủ sáu nhóm; khác quality gate hiện hành |
| `inspect_weighted_pair.py` | Xuất phân tích cặp theo thí nghiệm trọng số |
| `render_similarity_report.py` | Tạo báo cáo Markdown từ log, mặc định vào `outputs/`; chỉ cập nhật docs lịch sử khi có chủ đích |
| `run_visual_demo.py` | Viewer read-only cho log weighted-similarity tại cổng 8001; không nhận query mới |

Không xóa các công cụ này chỉ vì có UI mới: chúng còn phục vụ đối chứng và một số
unit test. Không dùng kết quả của viewer log để khẳng định điểm của API hiện hành.
