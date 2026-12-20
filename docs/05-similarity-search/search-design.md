# Thiết kế tìm kiếm tương đồng

Tài liệu chính hiện hành là [công thức và cách tăng tốc runtime](runtime-search.md).
Trang này chỉ dẫn các quyết định để không nhầm thử nghiệm với mã đang chạy.

## Quyết định hiện hành

Giữ sáu vector A–F riêng. Chuẩn hóa mỗi chiều bằng profile fit từ gallery, kiểm tra
chất lượng/mask rồi tính khoảng cách trên các chiều hợp lệ chung. Đổi khoảng cách
thành điểm nhóm `2^(-d_g/m_g)`, kết hợp trọng số, xếp **giảm dần điểm**.
Ứng viên cần support tối thiểu 70%; không hạ ngưỡng chỉ để ép đủ năm kết quả.

Luồng phục vụ và phép đối chiếu:

1. HNSW A–F: tối đa `M` ứng viên mỗi nhóm, hợp ID rồi chấm lại vector gốc trên tập con.
2. Exact NumPy: quét toàn bộ catalog chỉ trong phép kiểm chứng ngoại tuyến.

ANN vẫn có thể bỏ sót láng giềng toàn cục dù điểm chấm lại là chính xác.

[Báo cáo exact/HNSW](../06-evaluation/hybrid-search-evaluation.md) giữ số liệu
đối chiếu trên 599 video. CLI và API đều dùng HNSW; benchmark dùng exact ngoại tuyến.

## Các thí nghiệm được giữ để đối chứng

- [Bốn phép đo](../06-evaluation/similarity-scenarios.md).
- [Trọng số và hiệu chỉnh khoảng cách](../06-evaluation/weighted-similarity.md).
- [So sánh một cặp video](../06-evaluation/video-pair-similarity-comparison.md).
- [Đánh giá runtime trước đổi DB](../06-evaluation/runtime-validation.md).

Các báo cáo này có ngày chạy và protocol riêng. Quy tắc cũ “đủ sáu nhóm trước,
thiếu Top-5 mới fallback partial” không còn là thuật toán runtime; không lấy số
đo của protocol đó để mô tả chất lượng hiện tại.
