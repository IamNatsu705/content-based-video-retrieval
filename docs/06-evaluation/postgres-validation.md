# Kiểm chứng chuyển hệ thống sang PostgreSQL

Ngày 25/11/2026, runtime chuyển sang PostgreSQL 16.16 trong Docker. API, CLI,
importer và benchmark không còn import hoặc fallback sang SQLite. Dữ liệu được
nhập lại từ sáu JSONL gốc, không phụ thuộc file DB nhúng cũ.

## Tính đúng của lưu trữ và xếp hạng

`scripts/verify_postgres.py` kiểm tra toàn bộ kho active:

| Kiểm tra | Kết quả |
| --- | --- |
| Video và hàng nhóm | 599 video, 3.594 hàng; A–F mỗi nhóm 599 |
| Vector float64, mask, count, ratio và quality | Khớp chính xác nguồn JSONL |
| Mean/std, chiều active, thang khoảng cách và trọng số | Khớp profile fit lại cùng seed từ nguồn |
| Kết quả truy vấn catalog | Cả 599 query khớp toàn bộ danh sách và các điểm giải thích |
| Điều kiện xếp hạng | Giữ nguyên quality_gated_exact; không sửa công thức hoặc nới ngưỡng để chuyển DB |

67 unittest đã qua, gồm các công thức/video thật, bốn ca PostgreSQL tích hợp
trong DB `cbvr_test`, lỗi dịch vụ trả HTTP 503 và kiểm tra sai số chẩn đoán.
Các ca DB xác nhận round-trip giữ dữ liệu/điểm, mặc định không công bố đè, `--force`
giữ phiên bản trước, nhập lỗi rollback toàn snapshot, SQL từ chối sai dimension và
FK mồ côi. Test không sửa dữ liệu kho demo.

Kết quả này chứng minh việc chuyển lớp lưu trữ không làm thay đổi kết quả hiện tại;
không chứng minh truy hồi đúng với mọi nội dung mới.

## Đánh giá chất lượng và thời gian

Chạy lại `scripts/benchmark_runtime.py`: năm person-disjoint fold, profile fit
trên gallery, query thất bại tính 0. P@5 **80,10%**, mAP@5 **76,90%**, đủ Top-5
cho **558/599** query; baseline ngẫu nhiên kỳ vọng **16,67%**. Các giá trị bằng
lần trước chuyển DB. Đây vẫn là đánh giá thăm dò vì dataset đã được dùng để so
sánh cấu hình; chi tiết theo lớp ở [báo cáo gốc](runtime-validation.md).

Lần đo qua IPv4 loopback, Python 3.11.9/NumPy 2.4.6 trên Windows, PostgreSQL 16.16
trong Docker Desktop:

| Phép đo | Median | p95 | Số lượt |
| --- | ---: | ---: | ---: |
| Nạp PostgreSQL và chuẩn bị engine | 308,18 ms | 333,61 ms | 5 |
| Ranking tạo lại cột mỗi query | 4,5058 ms | 11,0127 ms | 1.797 |
| Ranking cache cột active | 3,5844 ms | 8,8056 ms | 1.797 |

Cache nhanh hơn 1,257 lần theo median trong lần này; toàn bộ 1.797 Top-5 giống
nhau, sai khác điểm tối đa 3,33×10⁻¹⁶. Ranking chỉ đo tính toán trong RAM, không
gồm kết nối/nạp DB, decode, trích query hoặc HTTP. Năm lần nạp không phải phép đo
cold-cache hệ điều hành. Tải nền máy thay đổi giữa các lần đo; không dùng số này
so trực tiếp với mốc 1,33 ms của phiên làm việc cũ để kết luận DB làm ranking
nhanh/chậm hơn. Hai bản đối chiếu trong cùng lượt mới là phép thử cache.

Một lỗi cấu hình local đã được đo: kết nối `localhost` mất 5,041 s, còn
`127.0.0.1` mất 0,040 s. Compose chỉ publish IPv4 loopback; cấu hình Python local
được đổi host sang `127.0.0.1`, giữ nguyên credentials. Đây là độ trễ thiết lập
kết nối, không phải độ phức tạp thuật toán tìm kiếm.

## Kiểm chứng API và tái lập giữa môi trường

Smoke trên API Windows dùng PostgreSQL kiểm tra health/catalog, HTML/CSS/JS,
Top-5, 324 chiều giải thích, ảnh thật của ca thành công và ít quan sát, upload
đổi tên, phát WebM, từ chối ID lạ/path traversal/K không hợp lệ. Bản sao đổi tên
tìm lại nguồn ở hạng 1; trên môi trường gốc điểm bằng 1 và ảnh trích lại khớp
vector/mask đã lưu.

Container ban đầu tự lấy OpenCV 5.1.0.95, khác bản 5.0.0.93 dùng tạo kho, và ghi
nhận sai khác tối đa khoảng 1,79×10⁻⁷ ở A–D, mask giống nhau, E/F khớp tuyệt đối
ở mẫu boxing. Sau khi cố định NumPy 2.4.6, OpenCV 5.0.0.93 và SciPy 1.17.1,
cả ca thành công và ca ít quan sát trong Docker khớp tuyệt đối vector/mask;
upload tìm nguồn hạng 1 với điểm 1. Không suy từ hai mẫu rằng mọi CPU/môi trường
đều bảo đảm bit-exact; thông tin sai số vẫn được báo tách biệt để phát hiện drift.

API hiện báo riêng:

- `matches_stored_features`: vector và mask khớp tuyệt đối;
- `numerically_equivalent`: mask phải khớp và vector thỏa
  `abs(new−stored) ≤ 1e−6 + 1e−6×abs(stored)`;
- `comparison`: sai khác cực đại và trạng thái từng nhóm.

Sai số này **chỉ phục vụ chẩn đoán**, không sửa vector, mask, điểm, ngưỡng support
hay kết quả kho. UI không gọi gần bằng là khớp tuyệt đối. Smoke mặc định vẫn yêu
cầu exact; chỉ khi kiểm tra khác nền tảng mới dùng `--allow-numeric-drift`, ghi rõ
chế độ trong báo cáo và yêu cầu upload tìm nguồn hạng 1 với sai khác điểm <1e−6.
Nếu vượt sai số hoặc khác mask, smoke vẫn thất bại.

HTTP và dữ liệu ảnh không thay thế nghiệm thu bố cục/tương tác trực tiếp trên
trình duyệt; phần đó vẫn chưa xác nhận do công cụ điều khiển Windows trước đây bị dừng.

## Lệnh tái lập

Kích hoạt `.venv`, cấu hình `.env` và chạy PostgreSQL theo [demo-guide](../07-demo/demo-guide.md).
Các lệnh sau chỉ đọc kho demo, ngoại trừ script build đã được mô tả riêng:

```powershell
$env:PYTHONPATH = "src"
python scripts/verify_postgres.py
python scripts/benchmark_runtime.py
python scripts/smoke_test_runtime.py --base-url http://127.0.0.1:8074
python scripts/smoke_test_runtime.py --base-url http://127.0.0.1:8000 --output outputs/evaluation/postgres-compose-smoke
```

Để chạy đủ test, tạo DB `cbvr_test` riêng, đặt `CBVR_TEST_DATABASE_URL` tới đó và
`CBVR_INTEGRATION_TESTS=1`, rồi `python -m unittest discover -s tests -v`.
Không đặt biến test thì các test tích hợp được skip, không giả báo đã kiểm chứng DB.
Test có ghi không được trỏ vào DB demo. Role test cần quyền tạo schema và ghi trên
DB test, không cần quyền trên kho sản xuất.

Các bằng chứng máy đọc được (Git ignore):

- `outputs/evaluation/postgres-migration.json`;
- `outputs/evaluation/postgres-runtime-review.json`;
- `outputs/evaluation/postgres-runtime-smoke/`;
- `outputs/evaluation/postgres-compose-smoke/` cho lần kiểm tra Linux container.

Docker Compose đã build và chạy cả API lẫn PostgreSQL. Smoke cuối dùng chế độ
strict trên cả Windows và container; `--allow-numeric-drift` chỉ là lựa chọn
chẩn đoán có ghi nhận rõ khi kiểm tra một môi trường khác, không cần bật cho hai
mẫu nghiệm thu cuối cùng.

## Phạm vi mở rộng còn lại

PostgreSQL đã được triển khai, nhưng ANN, tự đồng bộ snapshot nhiều worker, role
API chỉ đọc và triển khai công khai chưa được nghiệm thu. Compose hiện phục vụ
demo local; tài khoản khởi tạo DB chưa phân tách quyền importer/API. Lộ trình và
điều kiện chọn index được ghi trong [thiết kế PostgreSQL](../04-database/postgres-runtime.md).
