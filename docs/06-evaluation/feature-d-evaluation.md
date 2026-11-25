# Đánh giá đặc trưng D

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Mục tiêu và giao thức

Đợt đánh giá ngày 13/11/2026 kiểm tra tính toàn vẹn, độ phủ temporal và hiệu
quả truy hồi độc lập của vector D 84 chiều. Không có dữ liệu nào được ghi vào
PostgreSQL hoặc pgvector.

Mỗi chiều D được chuẩn hóa z-score trên 599 vector mà không dùng nhãn. Truy
hồi dùng khoảng cách Euclidean và Top-5. Nhãn hành động/mã người chỉ được đọc
từ đường dẫn sau khi vector đã hoàn tất, chỉ để tính metric. Hai giao thức:

1. loại chính video truy vấn nhưng giữ video khác của cùng người;
2. loại toàn bộ video cùng người để đánh giá cross-person.

Đây là đánh giá thăm dò, chưa phải test độc lập. Pipeline và visualization đã
được kiểm tra trên cùng dataset; z-score cũng dùng toàn bộ 599 vector. Kết quả
cuối cần cố định tham số trên tập phát triển và đánh giá người chưa dùng.

## Tính toàn vẹn và chi phí

| Chỉ số | Kết quả |
| --- | ---: |
| Video hoàn thành | 599/599 |
| Video lỗi | 0 |
| Kích thước ma trận | 599 × 84 |
| Đường dẫn duy nhất | 599/599 |
| Vector có giá trị không hữu hạn | 0 |
| Số chiều hằng | 0/84 |
| Thời gian thực toàn lượt, 4 tiến trình | 162,3 giây |
| Tổng thời gian từng tác vụ trong worker | 644,1 giây |
| Trung bình từng video trong worker | 1,075 giây |
| Phân vị 95% thời gian từng video | 1,901 giây |
| Unit/integration test toàn bộ | 29/29 đạt |

Đối chiếu 12 clip cho thấy chạy tuần tự và song song tạo vector/quality giống
hệt, sai khác tuyệt đối lớn nhất bằng 0.

## Độ phủ temporal

| Chỉ số | Kết quả |
| --- | ---: |
| Tỷ lệ frame vùng người hợp lệ trung bình | 86,33% |
| Tỷ lệ cặp flow hợp lệ trung bình | 86,64% |
| Tỷ lệ quan sát hàng trung bình | 78,07% |
| Độ dài đoạn liên tục trung bình | 67,16 frame |
| Tỷ lệ đoạn liên tục/trục thời gian trung bình | 61,43% |
| Lag cố định hợp lệ | 18.225/28.752 (63,39%) |
| Đỉnh lặp hợp lệ | 2.602/3.594 (72,40%) |
| Video không có đỉnh hợp lệ ở mọi hàng | 61 |
| Mean bốn đoạn hợp lệ | 13.867/14.376 (96,46%) |
| Video dưới 50% độ phủ flow | 36 |

Tỷ lệ hợp lệ theo lag:

| Lag (frame) | Tỷ lệ hợp lệ |
| ---: | ---: |
| 3 | 77,82% |
| 5 | 77,82% |
| 8 | 77,82% |
| 12 | 77,82% |
| 16 | 70,34% |
| 24 | 53,45% |
| 32 | 42,35% |
| 48 | 29,66% |

Bốn lag đầu cùng tỷ lệ vì điều kiện $n\ge25$ chi phối; lag dài giảm dần do
đòi hỏi $n\ge2\ell$. Việc lag 48 chỉ hợp lệ ở 29,66% hàng-video là cờ chất
lượng theo thiết kế, không phải lỗi hay bằng chứng “không lặp”.

Hai dạng low-coverage được kiểm tra trực quan:

- flow thấp (artifact cục bộ: `outputs/intermediate-results/feature-d/visualizations/low-coverage/handwaving/person22_handwaving_d2.png`):
  `person22_handwaving_d2.mp4` chỉ có 7/174 cặp hợp lệ, không có lag/đỉnh;
- liên tục theo hàng thấp (artifact cục bộ: `outputs/intermediate-results/feature-d/visualizations/short-continuity/boxing/person04_boxing_d3.png`):
  video có 111/111 cặp flow hợp lệ nhưng hộp bị kéo rộng bởi cấu trúc nền,
  khiến năm hàng không đồng thời có đủ hai ô B; chỉ 8/48 lag hợp lệ.

Trường hợp thứ hai cho thấy chỉ báo độ phủ flow tổng thể chưa đủ cho D; phải
giữ thêm `row_valid`, đoạn liên tục và cờ từng lag.

## Hiệu quả truy hồi Top-5

| Metric | Loại video truy vấn | Loại mọi video cùng người |
| --- | ---: | ---: |
| Top-1 accuracy | 76,79% | 74,29% |
| Hit rate@5 | 94,49% | 93,99% |
| Precision@5 | 68,25% | 67,18% |
| mAP@5 | 62,26% | 60,79% |
| Precision@5 ngẫu nhiên kỳ vọng | 16,53% | 16,67% |
| Mức tăng Precision@5 so với ngẫu nhiên | 4,13× | 4,03× |

Precision@5 theo lớp trong giao thức cross-person:

| Lớp | Precision@5 |
| --- | ---: |
| boxing | 45,40% |
| handclapping | 66,06% |
| handwaving | 77,60% |
| jogging | 68,60% |
| running | 68,00% |
| walking | 77,40% |

Loại cùng người làm Precision@5 giảm 1,07 điểm phần trăm. D vẫn cao hơn ngẫu
nhiên hơn bốn lần, nhưng cần held-out theo người để đánh giá khái quát chắc
chắn hơn.

D đứng riêng đạt 67,18%, thấp hơn A (69,05%) và B (80,23%) nhưng cao hơn C
(60,23%) trên cùng giao thức thăm dò. Đáng chú ý, running tăng từ 59,80% ở B
lên 68,00% ở D, phù hợp vai trò nhịp/diễn biến. Đây là so sánh mô tả, chưa có
kiểm định thống kê và chưa chứng minh tổ hợp nào tối ưu.

## Phân tích nhầm lẫn

Trong giao thức cross-person:

- handwaving đúng Top-1 85/100, walking 79/100, running 76/100;
- 28/100 boxing bị xếp handclapping; boxing chỉ đúng 59/100;
- 14/100 jogging thành running và 10/100 thành walking;
- 12/100 running thành jogging.

D giữ nhịp nhưng ít thông tin về hướng/vị trí cụ thể, nên các cử động tay tại
chỗ có nhịp tương tự vẫn dễ lẫn, đặc biệt boxing–handclapping. Ngược lại,
running được hưởng lợi từ cấu trúc temporal. Điều này củng cố vai trò bổ sung
của D cho B, không phải thay thế B.

## Kết luận hiệu quả

Theo tiêu chí thăm dò, D **có hiệu quả và mang thông tin bổ sung**: hoàn thành
599/599 video, không có chiều hằng và Precision@5 cross-person cao hơn ngẫu
nhiên 4,03 lần. Tín hiệu temporal hữu ích cho locomotion, nhưng 36 video có
độ phủ flow thấp, 61 video không có đỉnh hợp lệ và lag dài thường thiếu.

Các bước cần giữ:

1. lưu D riêng cùng cờ từng lag/đỉnh/đoạn;
2. không coi lag thiếu là tương quan 0 hợp lệ hoặc “không lặp”;
3. đánh giá held-out theo người;
4. làm ablation `B`, `D`, `B+D`, rồi `A+B+C+D` trước khi chọn trọng số;
5. không diễn giải peak lag trực tiếp thành tần số bước chân/vỗ tay vật lý.

## Kết quả có thể tái tạo

```powershell
$env:PYTHONPATH = "src"
python scripts/extract_feature_d.py data/raw `
  --output outputs/extracted-features/feature-d/all-videos.jsonl `
  --log-file outputs/intermediate-results/feature-d/extraction-all.log `
  --workers 4

python scripts/evaluate_feature_d.py `
  outputs/extracted-features/feature-d/all-videos.jsonl `
  --output outputs/evaluation/feature-d-evaluation.json
```

Kết quả chi tiết:

- `outputs/extracted-features/feature-d/all-videos.jsonl`;
- `outputs/intermediate-results/feature-d/extraction-all.log`;
- `outputs/evaluation/feature-d-evaluation.json`;
- `outputs/intermediate-results/feature-d/visualizations/`.

Các output trên bị Git bỏ qua; báo cáo này lưu số liệu cần thiết để đối chiếu.
