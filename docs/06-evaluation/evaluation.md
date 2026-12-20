# Đánh giá hệ thống

## Kết quả cần đọc trước

| Phép đo | Kết quả | Ý nghĩa / giới hạn |
| --- | --- | --- |
| P@5 và mAP@5 exact | 80,10% và 76,90% trên 599 query | Năm fold tách người; đánh giá công thức chấm điểm, chưa đo HNSW trên từng fold |
| Đủ Top-5 trong phép exact | 558/599 | 41 query thiếu bằng chứng; không ép trả đủ năm |
| PostgreSQL round-trip | Đối chiếu 599 query với export | Kiểm chứng lưu/đọc và ranking, không phải phép đo độ đúng nhãn |
| HNSW so exact, M=50 | Agreement/Recall@5 100% trên active catalog 599 video ngày 26/11/2026 | p95 25,809 ms so với exact 5,441 ms; không suy ra P@5/mAP@5 theo năm fold |

Luồng phục vụ hiện dùng HNSW rồi chấm lại A–F; exact chỉ là bộ đối chiếu ngoại tuyến.
HNSW chưa nhanh hơn ở quy mô 599 video trong lượt đo hiện hành. Thời gian trên là
chấm điểm vector/tìm ứng viên, không gồm trích xuất video mới. Xem
[protocol và bảng HNSW đầy đủ](hybrid-search-evaluation.md).

Các số đo dưới đây là báo cáo có ngày chạy, không tự cập nhật mỗi lần chạy code.
Đánh giá A–F độc lập, thử nghiệm đủ sáu nhóm và runtime quality-gated dùng protocol
khác nhau; không so trực tiếp các phần trăm như thể cùng một thí nghiệm.
Các artifact `outputs/...` không nằm trong Git; xem [danh mục script](../../scripts/README.md)
và [hướng dẫn bàn giao minh chứng](../07-demo/intermediate-evidence-guide.md).

## Báo cáo chi tiết

Kết quả runtime hiện hành ở [kiểm chứng PostgreSQL](postgres-validation.md).
[Lần chạy lại và ablation tiền xử lý](preprocessing-evaluation.md) đối chiếu ảnh
gốc, Gaussian, CLAHE và làm nét trên cùng protocol person-disjoint.
[Báo cáo runtime trước chuyển DB](runtime-validation.md) giữ số đo lịch sử,
person-fold, baseline và phân tích các ca thiếu dữ liệu. Các báo cáo bên dưới
phân tích riêng từng đặc trưng và có thể dùng protocol khác.

Đánh giá thực nghiệm độc lập đã được thực hiện cho:

- [đặc trưng A](feature-a-evaluation.md);
- [đặc trưng B](feature-b-evaluation.md);
- [đặc trưng C](feature-c-evaluation.md);
- [đặc trưng D](feature-d-evaluation.md);
- [đặc trưng E](feature-e-evaluation.md);
- [đặc trưng F](feature-f-evaluation.md).
