# Đánh giá lại retrieval và tiền xử lý ảnh

Ngày chạy lại: 25/11/2026. Các output máy đọc được:

- `outputs/evaluation/postgres-runtime-rerun-20261125.json`;
- `outputs/evaluation/preprocessing-ablation-20261125.json`;
- `outputs/evaluation/preprocessing-failed-full-20261125.json`;
- `outputs/evaluation/preprocessing-failed-folds-20261125.json`.

## 1. Baseline runtime chạy lại

Protocol gồm năm fold tách theo người. Người của query không nằm trong gallery;
profile được fit chỉ từ gallery, nhãn chỉ được dùng để chấm kết quả sau xếp hạng.
Query không có kết quả được tính 0, không bị xóa khỏi mẫu số.

| Chỉ số | Kết quả |
| --- | ---: |
| Query | 599 |
| Có đủ Top-5 | 558 |
| Coverage | 93,16% |
| Precision@5 | 80,10% |
| mAP@5 | 76,90% |
| P@5 ngẫu nhiên kỳ vọng | 16,67% |
| Ranking median | 3,354 ms |
| Ranking p95 | 6,052 ms |

Tốc độ chỉ đo phần ranking trong RAM, không gồm decode, A--F, HTTP hoặc vẽ ảnh.

## 2. Các phương án tiền xử lý đã thử

| Phương án | Cấu hình | Giả thuyết |
| --- | --- | --- |
| Ảnh gốc | chỉ grayscale hiện hành | baseline |
| Gaussian | kernel 3x3, sigma 0,8 | giảm nhiễu nén trước flow/tách vùng |
| CLAHE | clip 2,0; ô 8x8 | tăng tương phản cục bộ ở người/nền gần nhau |
| Unsharp | 1,5 ảnh - 0,5 Gaussian sigma 1,0 | làm biên rõ hơn |

Sàng lọc 12 query cân bằng sáu hành động cho thấy không có phép biến đổi nào thắng
đồng thời ở mọi metric. Unsharp tăng P@5 nhẹ trong mẫu thuận lợi nhưng chậm hơn.
Trên đủ 41 query baseline bị `insufficient_features`, Unsharp không cứu được ca
nào, nên bị loại trước vòng kiểm chứng chính.

## 3. Kiểm chứng đúng 5 fold trên 41 query thất bại

Mỗi query vẫn được tìm trong gallery không chứa người đó và dùng profile fit từ
gallery. Chỉ query thất bại mới được thử lại; 558 query đã thành công giữ nguyên.

| Fallback | Cứu được | Top-1 đúng | P@5 trên ca được cứu | Thời gian A--F + search/query |
| --- | ---: | ---: | ---: | ---: |
| Gaussian 3x3 | 7/41 | 5 | 68,57% | 2,652 s |
| CLAHE | 10/41 | 8 | 88,00% | 2,965 s |

Hai phương án cứu các query không hoàn toàn trùng nhau. Quy tắc kết hợp không dùng
nhãn: chọn biến thể có nhiều nhóm query hợp lệ hơn, sau đó chọn tổng observation
ratio lớn hơn; nếu hòa thì ưu tiên Gaussian vì biến đổi nhẹ hơn.

| Chỉ số | Baseline | Kịch bản query-only (bị loại) |
| --- | ---: | ---: |
| Query có kết quả | 558/599 | 572/599 |
| Coverage | 93,16% | 95,49% |
| Precision@5 toàn bộ | 80,10% | 82,14% |
| mAP@5 toàn bộ | 76,90% | 78,83% |
| Query thất bại được cứu | -- | 14/41 |
| Top-1 đúng trong số được cứu | -- | 13/14 |
| P@5 trong số được cứu | -- | 87,14% |

Các số cột query-only chỉ là chẩn đoán về khả năng cứu mask. Chúng **không được
chấp nhận làm cải thiện hệ thống**, vì query đã biến đổi nhưng gallery vẫn dùng
ảnh gốc. Hai phía khi đó không còn tuân theo cùng một hàm tạo vector.

## 4. Có nên “làm rõ nét” mọi video không?

Không. A--D/F phụ thuộc sai khác thời gian và optical flow; làm nét có thể khuếch
đại block/noise nén thành chuyển động giả. E cố ý đo hình dạng và mức xám, nên
CLAHE toàn cục sẽ đổi ý nghĩa descriptor. Pipeline hiện tại đã có các bước phù
hợp hơn: grayscale, Gaussian nội bộ trước ngưỡng chuyển động, Otsu có ngưỡng sàn,
morphology, làm trơn hộp theo thời gian và chuẩn hóa vùng người 32x32 cho E.

Quyết định cuối cùng là **không thêm fallback và không đổi runtime**:

1. Mọi video gallery và mọi video query tiếp tục đi qua cùng pipeline hiện tại.
2. Không dùng unsharp, CLAHE, Gaussian bổ sung hoặc upscale cho riêng query.
3. Nếu muốn xét một tiền xử lý mới, phải tạo một extractor version mới, áp dụng
   cùng phép biến đổi cho toàn bộ 599 video và query, trích lại A--F, fit lại
   profile trong từng fold rồi so P@5/mAP@5 với baseline.
4. Chỉ thay pipeline nếu phương án mới tăng chất lượng trên đánh giá đầy đủ mà
   không làm coverage, thời gian và tính giải thích xấu đi.

Như vậy thí nghiệm Gaussian/CLAHE được giữ làm bằng chứng rằng thay đổi cục bộ có
thể làm mask khác đi, đồng thời là lý do **không** triển khai một quy trình bất
đối xứng giữa query và gallery.

Kết luận chỉ áp dụng cho KTH và cấu hình hiện hành; video miền khác cần benchmark
riêng thay vì mặc định tăng tương phản hoặc làm nét.
