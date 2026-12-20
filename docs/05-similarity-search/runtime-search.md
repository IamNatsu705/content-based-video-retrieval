# Tìm kiếm HNSW và xếp hạng lại theo A–F

Runtime dùng sáu chỉ mục HNSW để lấy tối đa `M=50` ứng viên mỗi nhóm đủ dùng,
hợp ID rồi chấm lại vector gốc bằng công thức và quality gate dưới đây. Exact
quét toàn kho chỉ dùng làm bộ đối chiếu ngoại tuyến.

## Quy trình và lý do từng bước

| Bước | Đầu vào → đầu ra | Lý do |
| --- | --- | --- |
| Chuẩn bị kho | PostgreSQL snapshot → ma trận gốc, mask, profile → z-score/cột active lưu RAM | Tránh lặp I/O và phép biến đổi không phụ thuộc query |
| Nhận query | File MP4 → lấy mẫu toàn thời lượng ở 25 Hz, thu nhỏ giữ tỷ lệ → A–F + mask + quality; hoặc ID → vector đã lưu | File mới thích nghi FPS/kích thước rồi chạy đúng extractor; catalog không cần trích lại để tìm kiếm |
| Kiểm tra quan sát | Quality → nhóm đủ dùng | Đo quá ít không đủ chứng cứ; missing không phải chuyển động bằng 0 |
| Chuẩn hóa query | x, mean, std của kho → z | Đưa các đơn vị về thang so sánh chung; không fit trên query |
| Lấy ứng viên | Sáu HNSW theo active catalog → tối đa 6M lượt ID nếu cả sáu nhóm đủ dùng | Mỗi nhóm A–F đề xuất ứng viên độc lập |
| Hợp ID | Ứng viên từng nhóm → tập ID duy nhất | Không chấm một video nhiều lần |
| So sánh theo nhóm | z query, z kho và mask giao → d từng nhóm | Chỉ so dữ liệu thực sự quan sát được ở cả hai video |
| Kiểm tra support | Các chiều và nhóm chung → ứng viên đủ điều kiện | Hạn chế điểm cao chỉ vì so được một phần rất nhỏ |
| Kết hợp và sắp xếp | d → điểm nhóm → điểm tổng → tối đa 5 video | Giải thích đóng góp từng nhóm và kiểm tra lại phép tính |

## Công thức đang chạy

Với nhóm g, chiều j, chuẩn hóa `z[g,j]=(x[g,j]−mean[g,j])/std[g,j]`.
Chỉ fit trên quan sát hợp lệ, nhóm có ít nhất 25 quan sát và tỷ lệ quan sát ≥50%.
Chiều có dưới hai quan sát hoặc std ≤1e−8 không tham gia so sánh.

Nhóm query/ứng viên cần ≥25 quan sát, tỷ lệ ≥50%, và mask hợp lệ ở ≥50% số chiều
active. Một cặp chỉ so nhóm khi phần giao J có ≥50% số chiều active của nhóm:

```text
d_g = sqrt( Σ[j thuộc J_g] (z_query,j − z_video,j)^2 / |J_g| )
s_g = 2^(−d_g / m_g)
S   = Σ[g so được] w_g × s_g / Σ[g so được] w_g
```

Chia số chiều tránh nhóm B120 tự áp đảo A16. `m_g` là trung vị khoảng cách các cặp
gallery được lấy mẫu bằng seed cố định, không dùng nhãn; chia m giúp hiệu chỉnh
thang của từng nhóm. `d=0` cho `s=1`, `d=m` cho `s=0,5`, `d=2m` cho `s=0,25`.
Đây là điểm giảm đơn điệu theo khoảng cách, **không phải xác suất**.

| Nhóm | A | B | C | D | E | F |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Trọng số | 0,16 | 0,32 | 0,16 | 0,24 | 0,04 | 0,08 |

B mô tả vị trí/hướng cử động, D mô tả nhịp nên được ưu tiên cho bài toán hành động;
E chủ yếu bổ trợ ngoại hình nên có trọng số thấp. Đây là cấu hình cố định đã được
so sánh thăm dò, không phải tối ưu toàn cục. Hàm fit không nhận nhãn, nhưng việc xem
kết quả đánh giá để lựa chọn cấu hình khiến dataset không còn là tập kiểm thử cuối
cùng chưa từng sử dụng. Xem [so sánh trọng số](../06-evaluation/weighted-similarity.md).

## Dữ liệu thiếu và điều kiện xếp hạng

Gọi Gq là nhóm query đủ dùng, Qg là các chiều hợp lệ của query trong profile:

```text
support = Σ[g so được] (w_g × |J_g| / |Q_g|) / Σ[g thuộc Gq] w_g
```

Query cần ít nhất hai nhóm đủ dùng, có ít nhất một nhóm A/B/C/D. Mỗi ứng viên cũng
phải so được ít nhất hai nhóm, có nhóm A/B/C/D và support ≥0,70. Mẫu số chấm điểm
chỉ gồm nhóm so được; nhóm thiếu không được coi là khoảng cách 0. Ví dụ query đủ
sáu nhóm, ứng viên chỉ thiếu D nhưng các chiều khác đầy đủ có support=0,76; chỉ
còn B thì support=0,32 và bị loại.

Tất cả kết quả đều qua cùng điều kiện. Tăng K không thay đổi tập hợp ứng viên đủ
điều kiện. `mode` phục vụ là `hnsw_rerank`. Sắp ổn định theo S giảm dần; khi hòa điểm giữ thứ tự catalog.
ID chỉ dùng lookup, loại chính query, trả kết quả; không cộng điểm theo tên/nhãn.

Các ngưỡng hiện được cố định trong `engine.py`; trường thresholds trong profile
lưu lại cấu hình dùng lúc tạo kho, chưa phải chức năng chỉnh ngưỡng trực tiếp trên UI.
Khi thay ngưỡng phải cập nhật code, xây lại profile/DB và đánh giá lại.

Có thể trả dưới năm hoặc không trả video khi thiếu bằng chứng. Không tự hạ ngưỡng
để đủ năm. Đây là giới hạn so với yêu cầu Top-5 cho mọi đầu vào; UI hiển thị rõ lý
do và cho xem ảnh trung gian. Các ngưỡng là quy ước vận hành, chưa chứng minh tối ưu.

## Các cách tăng tốc đã cân nhắc

| Phương án | Quyết định | Căn cứ |
| --- | --- | --- |
| Trích lại toàn kho mỗi query | Loại | Đặc trưng kho không đổi, lặp decode/flow là công việc dư thừa |
| Nạp một lần, exact NumPy theo lô | Đối chiếu ngoại tuyến | Giữ kiểm tra mask và đo Recall@5 của HNSW |
| Tạo lại các cột active mỗi query | Baseline đã chạy | Cùng công thức nhưng còn lặp sao chép/chọn cột |
| Cache cột active liên tục trong RAM | Chọn sau đo đối chiếu | Top-5 giống nhau 1.797 lượt; số đo PostgreSQL mới ở báo cáo kiểm chứng |
| Lọc theo nhãn hành động trước | Loại | Nhãn query mới chưa biết, làm sai bài toán tìm bằng nội dung |
| Sáu HNSW A–F rồi tính lại điểm | Luồng phục vụ | `M=50` giữ 100% Top-5 trên tập query 599 video đã đo |

Migration 002 tạo sáu HNSW riêng cho A16, B120, C24, D84, E48 và F32. Mỗi nhóm
query đủ chất lượng lấy `M` láng giềng; hệ thống hợp các ID rồi dùng lại nguyên
công thức mask-aware phía trên để xếp Top-5. ANN chỉ đề xuất ứng viên, không thay
vector/mask float64 có thẩm quyền. Nếu chỉ mục trả thiếu hàng so với số ứng viên
có thể lấy, runtime báo lỗi. Nếu sau khi chấm lại có dưới năm video đạt ngưỡng,
runtime trả đúng số đó và nêu lý do; không lấy thêm kết quả dưới ngưỡng.

Vector ANN float32 của mỗi nhóm có giá trị `z[g,j]` ở chiều active và hợp lệ;
chiều thiếu hoặc inactive được điền 0. Chỉ nhóm qua quality gate mới được lập
chỉ mục. HNSW dùng khoảng cách Euclid L2 trên vector này, khác `d_g` ở trên
vì `d_g` chỉ dùng chiều hợp lệ chung và chia cho số chiều đó. Vì vậy Top 50 của
chỉ mục không bảo đảm chứa Top 5 cuối; phải đo Recall@5 bằng exact ngoại tuyến.

Lượt hiệu chỉnh lịch sử trên 599 truy vấn cho `M={20,50,100,200}`,
`ef_search=200` (có thể quét tuần tự một nhóm):

| M | Top-5 giống exact | Recall@5 trên 558 query có kết quả | p95 exact | p95 hybrid |
| ---: | ---: | ---: | ---: | ---: |
| 20 | 99,833% | 99,964% | 5,855 ms | 24,504 ms |
| 50 | 100% | 100% | 5,925 ms | 25,542 ms |
| 100 | 100% | 100% | 6,032 ms | 26,370 ms |
| 200 | 100% | 100% | 6,802 ms | 32,385 ms |

Lượt đo cấu hình phục vụ ngày 26/11/2026 xác nhận cả sáu chỉ mục HNSW được dùng:
`M=50`, `ef_search=200`, Top-5 agreement và Recall@5 đều 100% trên các truy vấn
catalog đã đo, p95 HNSW **25,809 ms** so với exact ngoại tuyến **5,441 ms**.
Đây không phải P@5/mAP@5 trên năm fold tách người. HNSW chưa nhanh hơn exact ở
599 video. Với mỗi catalog mới cần chạy lại
`scripts/calibrate_hybrid_search.py` để đo Top-5 agreement, Recall@5 và toàn bộ
thời gian lấy ứng viên, hợp ID, đọc dữ liệu và chấm lại. Có thể lưu `M` và
`ef_search` của một mức đã đo bằng `--persist-limit M`. Kết quả cũ nằm trong
`outputs/evaluation/hybrid-search-calibration-20261125.json`.

Phần chấm lại tính trên số ID trong hợp ứng viên; có tối đa `6M` lượt ID trước khi loại trùng nếu cả sáu nhóm đều được tìm.
Kết quả 100% khớp Top-5 ở catalog 599 video không bảo đảm cho query hoặc catalog
mới; HNSW có thể bỏ sót ứng viên mà exact ngoại tuyến tìm được.

Số đo hiệu chỉnh HNSW gồm lấy ứng viên, hợp ID và chấm lại, không gồm đọc/trích
video, HTTP hoặc vẽ ảnh. Không dùng mốc xếp hạng RAM riêng để quảng cáo thời gian
upload end-to-end.
Lệnh tái lập và kết quả hiện hành ở [báo cáo PostgreSQL](../06-evaluation/postgres-validation.md).
