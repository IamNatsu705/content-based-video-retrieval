# Kiểm chứng hệ thống tìm kiếm hiện tại

> **Báo cáo lịch sử trước chuyển CSDL.** Runtime đã chuyển sang PostgreSQL,
> không còn dùng SQLite. Số đo/ngữ cảnh dưới đây được giữ nguyên để đối chiếu;
> lệnh, đường dẫn output và kết quả hiện hành ở [kiểm chứng PostgreSQL](postgres-validation.md).

Kết quả ngày 25/11/2026 áp dụng cho SQLite và exact NumPy với mode
`quality_gated_exact`. Đây là đánh giá thăm dò trên KTH, không phải chứng nhận
khả năng tổng quát hóa sang mọi video hoặc tập kiểm thử cuối chưa từng dùng.

## Tốc độ và tính tương đương

`scripts/benchmark_runtime.py` chạy hai cách chuẩn bị cột: tạo lại mỗi query và
cache một lần. Cả hai dùng cùng công thức, ngưỡng và dữ liệu. Chạy 599 query ×3,
đảo thứ tự hai cách giữa các lượt để giảm thiên lệch thứ tự, đối chiếu ID Top-5.

| Chỉ số | Tạo lại cột mỗi query | Cache cột trong RAM |
| --- | ---: | ---: |
| Số lượt mỗi cách | 1.797 | 1.797 |
| Median | 1,6035 ms | 1,3293 ms |
| p95 | 4,7451 ms | 4,0429 ms |

Tỷ số median là 1,206 lần, tức giảm khoảng 17,1% thời gian. Top-5 trùng nhau ở toàn
bộ 1.797 lượt, sai khác điểm lớn nhất 3,33×10⁻¹⁶ do số học dấu phẩy động.
Nạp DB và chuẩn bị engine: median 174,71 ms, p95 196,79 ms trên năm lần nạp;
không phải phép đo cold-cache hệ điều hành.

Đây là thí nghiệm riêng về cache cột, không phải so sánh SQLite với PostgreSQL,
không phải benchmark HNSW và không phải thời gian upload. Decode, trích đặc trưng,
HTTP, phát video và vẽ ảnh nằm ngoài phép đo xếp hạng. Thời gian có thể đổi theo
CPU, tải nền và phiên bản thư viện; cần chạy lại trên máy trình bày.

## Chất lượng truy hồi

Chia năm fold theo `(person_id−1) mod 5`: người thuộc query không nằm trong gallery
của fold đó. Mean/std và thang khoảng cách chỉ fit trên gallery; trọng số cố định.
Nhãn chỉ dùng xác định video liên quan sau khi đã xếp hạng. Relevance ở đây là cùng
nhãn hành động, không phải đánh giá chủ quan mọi kiểu giống nhau về hình ảnh.

P@5 là số video liên quan trong năm vị trí chia 5. AP@5 là tổng precision tại các
vị trí liên quan chia 5; mỗi lớp trong gallery có hơn năm video liên quan. Truy vấn
không có kết quả nhận 0, không bị loại khỏi mẫu số. Baseline ngẫu nhiên là kỳ vọng
từ tỷ lệ video cùng lớp trong gallery, không phải lượt chạy ngẫu nhiên được chọn tốt nhất.

| Hành động | Query | Đủ Top-5 | P@5 | mAP@5 |
| --- | ---: | ---: | ---: | ---: |
| boxing | 100 | 98 | 91,80% | 90,16% |
| handclapping | 99 | 91 | 83,03% | 81,52% |
| handwaving | 100 | 93 | 91,60% | 90,72% |
| jogging | 100 | 94 | 70,60% | 63,32% |
| running | 100 | 88 | 57,60% | 52,32% |
| walking | 100 | 94 | 86,00% | 83,44% |
| Toàn bộ | 599 | 558 | 80,10% | 76,90% |

Baseline ngẫu nhiên P@5 kỳ vọng 16,67%. Coverage 558/599=93,16%; 41 query không
đủ đặc trưng (`insufficient_features`). Running là lớp yếu nhất theo P@5; việc
phân biệt các dạng di chuyển và chất lượng vùng người vẫn là giới hạn cần khảo sát.

Không so trực tiếp số 80,10% với các báo cáo đơn nhóm dùng chuẩn hóa trên toàn kho
hoặc mask khác. Báo cáo trọng số cũ yêu cầu đủ sáu nhóm, phục vụ 500 query và đạt
71,52%; runtime hiện cho phép phần thiếu nhưng kiểm soát support. Đó là thay đổi
chính sách đủ dữ liệu, **không phải chất lượng tăng nhờ cache**. Tối ưu cache được
đánh giá riêng bằng đối chiếu kết quả giống nhau.

Các thử nghiệm trước đã dùng cùng dataset để xem xét cấu hình, vì vậy person-disjoint
không biến nó thành một tập test cuối hoàn toàn độc lập. Muốn kết luận cấu hình
tốt nhất cần khóa cấu hình rồi đánh giá trên dữ liệu chưa tham gia lựa chọn.

## Bằng chứng trung gian và lỗi có thể giải thích

Smoke HTTP kiểm tra hai video, mỗi video lấy sáu mốc frame và sáu ảnh mỗi mốc:

| Tình huống | Video | Điều quan sát được |
| --- | --- | --- |
| Thành công | boxing/person01_boxing_d1.mp4 | Trả Top-5, loại chính query, mọi support ≥70%; có lưới flow và ảnh người 32×32 |
| Ít quan sát | boxing/person16_boxing_d2.mp4 | Không xếp hạng; A–D/F chỉ có 14/126 cặp hợp lệ, E có 14/127 frame, đều thấp hơn ngưỡng |
| File mới đổi tên | Upload byte của video thành công với tên renamed-query.mp4 | Trích từ pixel, tìm lại bản gốc hạng 1, điểm 1; không suy nhãn từ tên file |

Trường hợp ít quan sát vẫn có thể có nhiều chiều vector được đánh dấu hợp lệ:
điều đó nghĩa là tính được thống kê từ một số phép đo, không nghĩa là đủ bằng chứng
để truy hồi. UI phân biệt rõ **chiều có phép đo**, **chiều active của profile** và
**nhóm đủ điều kiện so sánh**. Ở mốc ảnh thứ ba của ca này, vùng người không hợp lệ;
không vẽ một hộp/flow giả để tạo cảm giác đã phát hiện thành công.

Ảnh catalog được trích lại khi yêu cầu minh họa. Smoke xác nhận vector và mask của
cả hai ca khớp hoàn toàn dữ liệu kho. Ảnh upload lấy ngay từ lần trích dùng để tìm.
Các PNG thành công và thiếu quan sát đã được xem trực tiếp; không chỉ kiểm tra tên file.

## Kiểm thử phần mềm và phạm vi xác minh

- 62 unittest: công thức A–F, video thật, round-trip SQLite, support ≥70%, Top-K
  nhất quán, đổi tên metadata không đổi điểm, JSON không NaN và cảnh báo nhóm thiếu dữ liệu.
- Smoke HTTP: health/catalog, HTML/CSS/JS, tìm catalog, 324 chiều giải thích,
  ảnh trung gian, upload và WebM; ID lạ, truy cập đường dẫn không thuộc kho và K sai bị từ chối.
- Hai lần smoke upload cùng mẫu qua HTTP ghi nhận 4,072 s và 6,453 s; lần sau
  kiểm tra cả trạng thái nhóm đủ điều kiện mới bổ sung. Đây là quan sát đơn lẻ
  dưới tải máy khác nhau, không phải median/p95 hay phép đo tác động của sửa UI.
- JavaScript được kiểm tra cú pháp. Chưa nghiệm thu thao tác và bố cục trực tiếp
  trên trình duyệt: công cụ Windows trước đó không xác định URL đủ chắc chắn và đã dừng.
  Kiểm tra HTTP/PNG không thay thế kiểm tra responsive hoặc tương tác bằng chuột/bàn phím.

## Tái lập

Từ gốc dự án, với dataset, export và DB đã có:

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python scripts/benchmark_runtime.py
python -m compileall -q src scripts tests
node --check src/cbvr/api/search_static/app.js
```

Mở API ở terminal khác rồi chạy smoke (thay port bằng port đang dùng):

```powershell
python scripts/smoke_test_runtime.py --base-url http://127.0.0.1:8000
```

Kết quả máy đọc được nằm ở `outputs/evaluation/runtime-review.json`; smoke JSON
và 72 PNG nằm ở `outputs/evaluation/runtime-smoke/`. Các output bị Git ignore,
cần sao lưu kèm dữ liệu hoặc chạy lại script; bảng số liệu trên được lưu trong repo.
