# Tìm kiếm chính xác và tăng tốc bằng dữ liệu chuẩn bị sẵn

Runtime dùng sáu ma trận A–F trong RAM để chấm **mọi ứng viên đủ điều kiện**, rồi
sắp giảm dần điểm tương đồng. Tối ưu được chọn là nạp, chuẩn hóa và chọn cột một lần;
không thay công thức để đổi lấy tốc độ. Đây là exact search đối với công thức và
điều kiện chất lượng đã định nghĩa, không có nghĩa kết quả luôn cùng hành động.

## Quy trình và lý do từng bước

| Bước | Đầu vào → đầu ra | Lý do |
| --- | --- | --- |
| Chuẩn bị kho | PostgreSQL snapshot → ma trận gốc, mask, profile → z-score/cột active lưu RAM | Tránh lặp I/O và phép biến đổi không phụ thuộc query |
| Nhận query | File MP4 → A–F + mask + quality; hoặc ID → vector đã lưu | File mới chạy đúng extractor; catalog không cần trích lại để tìm kiếm |
| Kiểm tra quan sát | Quality → nhóm đủ dùng | Đo quá ít không đủ chứng cứ; missing không phải chuyển động bằng 0 |
| Chuẩn hóa query | x, mean, std của kho → z | Đưa các đơn vị về thang so sánh chung; không fit trên query |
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

Tất cả kết quả đều qua cùng điều kiện; không còn nhánh ưu tiên đủ nhóm rồi mới
fallback theo K. Tăng K không thay đổi tập hợp ứng viên đủ điều kiện. `mode` là
`quality_gated_exact`. Sắp ổn định theo S giảm dần; khi hòa điểm giữ thứ tự catalog.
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
| Nạp một lần, exact NumPy theo lô | Chọn | Đơn giản, giữ kiểm tra mask, phù hợp 599 video |
| Tạo lại các cột active mỗi query | Baseline đã chạy | Cùng công thức nhưng còn lặp sao chép/chọn cột |
| Cache cột active liên tục trong RAM | Chọn sau đo đối chiếu | Top-5 giống nhau 1.797 lượt; số đo PostgreSQL mới ở báo cáo kiểm chứng |
| Lọc theo nhãn hành động trước | Loại | Nhãn query mới chưa biết, làm sai bài toán tìm bằng nội dung |
| Sáu HNSW A–F rồi tính lại điểm | Đã triển khai, chưa kích hoạt ở catalog hiện tại | `M=50` giữ 100% Top-5 nhưng p95 chậm hơn exact ở 599 video |

Migration 002 tạo sáu HNSW riêng cho A16, B120, C24, D84, E48 và F32. Mỗi nhóm
query đủ chất lượng lấy `M` láng giềng; hệ thống hợp các ID rồi dùng lại nguyên
công thức mask-aware phía trên để xếp Top-5. ANN chỉ đề xuất ứng viên, không thay
vector/mask float64 có thẩm quyền. Nếu index lỗi hoặc không đủ năm kết quả hợp lệ,
hệ thống tự quay về exact.

Benchmark toàn bộ 599 truy vấn cho `M={20,50,100,200}`, `ef_search=200`:

| M | Top-5 giống exact | Recall@5 trên 558 query có kết quả | p95 exact | p95 hybrid |
| ---: | ---: | ---: | ---: | ---: |
| 20 | 99,833% | 99,964% | 5,855 ms | 24,504 ms |
| 50 | 100% | 100% | 5,925 ms | 25,542 ms |
| 100 | 100% | 100% | 6,032 ms | 26,370 ms |
| 200 | 100% | 100% | 6,802 ms | 32,385 ms |

Vì vậy `search_runtime_config.strategy` vẫn là `exact`. Đây là quyết định theo
số đo, không phải giả định HNSW luôn nhanh hơn. Khi catalog tăng, chạy lại
`scripts/calibrate_hybrid_search.py --activate`; chỉ bật khi Top-5 giống 100% và
p95 hybrid thấp hơn exact ít nhất 10%. Kết quả chi tiết nằm trong
`outputs/evaluation/hybrid-search-calibration-20261125.json`.

Độ phức tạp phần tính khoảng cách vẫn O(N×D), D tối đa 324; sắp xếp O(N log N).
Cache giảm công việc lặp, không biến thuật toán thành tìm kiếm dưới tuyến tính.
Với 599 hàng, giữ sắp xếp đầy đủ dễ hiểu, ổn định và nhanh hơn chi phí sáu lần đi
qua PostgreSQL. Khi có hàng nghìn video, phép hiệu chỉnh sẽ tìm điểm chuyển dựa
trên dữ liệu thay vì dùng một ngưỡng số lượng tùy ý.

Benchmark chỉ đo xếp hạng RAM, không gồm đọc/trích video, HTTP hoặc vẽ ảnh.
Không dùng mốc 1,33 ms để quảng cáo thời gian upload end-to-end.
Lệnh tái lập và kết quả hiện hành ở [báo cáo PostgreSQL](../06-evaluation/postgres-validation.md).
