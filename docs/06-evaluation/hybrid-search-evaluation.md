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

Kết luận: HNSW ở `M=50` khớp Top-5 trên tập query đã đo nhưng chưa có lợi về tốc độ ở 599 video, vì sáu truy vấn chỉ mục đắt hơn quét 599 hàng trong
RAM. Sáu index chiếm khoảng 1,8 MiB. PostgreSQL chọn quét tuần tự cho B120 ở quy
mô này trong lượt đo cũ.

## Đo lại cấu hình phục vụ ngày 26/11/2026

Sau migration 003, đo toàn bộ 599 truy vấn của active catalog với `M=50`,
`ef_search=200`. `EXPLAIN` xác nhận sáu truy vấn nhóm dùng sáu chỉ mục HNSW.
Có 558 truy vấn đủ đặc trưng và 41 truy vấn bị từ chối; không có lỗi truy vấn
hoặc thiếu số ứng viên theo nhóm.

| Top-5 agreement | Recall@5 trên 558 truy vấn | p95 exact ngoại tuyến | p95 HNSW và xếp hạng lại | Hợp ứng viên trung vị / p95 |
| ---: | ---: | ---: | ---: | ---: |
| 100% | 100% | 5,441 ms | 25,809 ms | 160 / 200 ID |

Các p95 bao gồm lấy ứng viên, hợp ID và chấm lại, không gồm trích xuất video
hoặc HTTP. HNSW vẫn chậm hơn exact ở 599 video. Kết quả này không bảo đảm độ
khớp hoặc thời gian cho catalog lớn hơn. Bản đo máy đọc ở
`outputs/evaluation/hybrid-search-calibration.json`; kiểm tra HTTP ở
`outputs/evaluation/postgres-runtime-smoke-20261126/summary.json`.

## Quy tắc đưa vào vận hành

`scripts/calibrate_hybrid_search.py` thử nhiều `M`, ghi toàn bộ bước
trung gian vào JSON và dùng exact làm bộ đối chiếu ngoại tuyến. Đánh giá:

- Top-5 agreement với exact bằng 100%;
- Recall@5 bằng 100% trên query được phục vụ;
- p95 của toàn bộ bước lấy ứng viên, hợp ID và chấm lại.

Runtime luôn dùng HNSW. `--persist-limit M` lưu `M` và `ef_search` đã đo cho
catalog hiện hành. Nếu HNSW trả thiếu hàng do lọc hoặc lỗi, runtime báo lỗi;
nếu dưới năm ứng viên qua quality gate, runtime trả đúng số video hợp lệ và lý do.

Tệp máy đọc lịch sử: `outputs/evaluation/hybrid-search-calibration-20261125.json`.
