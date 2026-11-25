# Đánh giá tối ưu exact và HNSW

Ngày đo: 25/11/2026. Catalog PostgreSQL gồm 599 video, 3.594 hàng A–F và 3.290
vector ANN qua quality gate. Báo cáo nhóm khác chỉ được dùng để gợi ý thử cache
vector; công thức và kết quả của họ không được coi là yêu cầu của hệ thống này.

## Các phương án đã thử

1. SQL trên bảng vector mỗi truy vấn: phù hợp quản trị nhưng phát sinh round-trip.
2. Exact NumPy: nạp snapshot, z-score, mask và cột active một lần vào RAM.
3. HNSW 6 nhóm: mỗi A–F lấy `M` ứng viên, hợp ID, sau đó chấm lại bằng đúng
   quality gate, mask, support và trọng số của exact.

Phương án 3 không dùng nhãn hành động. Giá trị 0 ở vector ANN chỉ đại diện chiều
thiếu trong tầng lấy ứng viên; điểm cuối luôn đọc vector và mask gốc.

## Kết quả

Mỗi query chạy exact trước rồi hybrid, trên toàn bộ 599 query catalog và loại chính query.
Lần đo này chưa đảo thứ tự hoặc tách warm-up nên có thể chịu ảnh hưởng cache/thứ tự đo. Có 558
query exact trả đủ Top-5; Recall@5 chỉ tính trên các query có kết quả exact.

| M mỗi nhóm | Top-5 agreement | Recall@5 | p95 exact | p95 hybrid |
| ---: | ---: | ---: | ---: | ---: |
| 20 | 99,833% | 99,964% | 5,855 ms | 24,504 ms |
| 50 | 100% | 100% | 5,925 ms | 25,542 ms |
| 100 | 100% | 100% | 6,032 ms | 26,370 ms |
| 200 | 100% | 100% | 6,802 ms | 32,385 ms |

Kết luận: chọn exact cho catalog hiện tại. HNSW đã đúng về kết quả từ `M=50`
nhưng chưa có lợi về tốc độ vì sáu truy vấn chỉ mục đắt hơn quét 599 hàng trong
RAM. Sáu index chiếm khoảng 1,8 MiB. PostgreSQL chọn quét tuần tự cho B120 ở quy
mô này và dùng HNSW cho các nhóm còn lại; planner được phép chọn đường rẻ nhất.

## Quy tắc đưa vào vận hành

`scripts/calibrate_hybrid_search.py --activate` thử nhiều `M`, ghi toàn bộ bước
trung gian vào JSON và chỉ đặt `strategy=hnsw_rerank` khi:

- Top-5 agreement với exact bằng 100%;
- Recall@5 bằng 100% trên query được phục vụ;
- p95 hybrid thấp hơn exact ít nhất 10%.

Nếu không đạt, cấu hình vẫn là exact. Nếu HNSW lỗi hoặc tập ứng viên không sinh
đủ năm kết quả hợp lệ, runtime quay về exact và trả lý do trong `retrieval_trace`.

Tệp máy đọc: `outputs/evaluation/hybrid-search-calibration-20261125.json`.
