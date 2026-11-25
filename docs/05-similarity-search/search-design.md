# Thiết kế tìm kiếm tương đồng

Tài liệu chính hiện hành là [công thức và cách tăng tốc runtime](runtime-search.md).
Trang này chỉ dẫn các quyết định để không nhầm thử nghiệm với mã đang chạy.

## Quyết định hiện hành

Giữ sáu vector A–F riêng. Chuẩn hóa mỗi chiều bằng profile fit từ gallery, kiểm tra
chất lượng/mask rồi tính khoảng cách trên các chiều hợp lệ chung. Đổi khoảng cách
thành điểm nhóm `2^(-d_g/m_g)`, kết hợp trọng số, xếp **giảm dần điểm**.
Ứng viên cần support tối thiểu 70%; không hạ ngưỡng chỉ để ép đủ năm kết quả.

Hai cách lấy ứng viên:

1. Exact NumPy: toàn bộ catalog đã nạp trong RAM; được chọn ở quy mô 599 video.
2. HNSW A–F: hợp ứng viên từ các nhóm, exact rerank trên tập con; có fallback.
   ANN vẫn có thể bỏ sót láng giềng toàn cục dù điểm rerank là chính xác.

[Báo cáo exact/HNSW](../06-evaluation/hybrid-search-evaluation.md) giải thích vì sao
chưa bật ANN ở catalog đã đo. CLI là exact baseline; API có thể dùng cấu hình HNSW.

## Các thí nghiệm được giữ để đối chứng

- [Bốn phép đo](../06-evaluation/similarity-scenarios.md).
- [Trọng số và hiệu chỉnh khoảng cách](../06-evaluation/weighted-similarity.md).
- [So sánh một cặp video](../06-evaluation/video-pair-similarity-comparison.md).
- [Đánh giá runtime trước đổi DB](../06-evaluation/runtime-validation.md).

Các báo cáo này có ngày chạy và protocol riêng. Quy tắc cũ “đủ sáu nhóm trước,
thiếu Top-5 mới fallback partial” không còn là thuật toán runtime; không lấy số
đo của protocol đó để mô tả chất lượng hiện tại.
