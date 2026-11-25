# Đánh giá đặc trưng A

## Mục tiêu và giao thức

Đợt đánh giá ngày 10/11/2026 kiểm tra ba câu hỏi: pipeline có chạy hết 599
video không, phép đo có đủ độ phủ không, và riêng A có mang thông tin truy hồi
hành động hay không. Không có dữ liệu nào được ghi vào pgvector.

Mỗi vector A được chuẩn hóa z-score theo từng chiều trên 599 vector, không
dùng nhãn trong chuẩn hóa. Khoảng cách truy hồi là Euclidean và lấy Top-5.
Nhãn thư mục chỉ dùng sau khi xếp hạng để tính metric. Có hai chế độ:

1. loại chính video truy vấn nhưng giữ các video khác của cùng người;
2. loại cả mọi video cùng người để giảm khả năng hưởng lợi từ ngoại hình và
   điều kiện quay của người truy vấn.

Đây là đánh giá thăm dò trên toàn dataset, chưa phải kết quả test độc lập:
tham số tiền xử lý đã được xem trực quan trên sáu clip đại diện và z-score
được ước lượng từ toàn bộ 599 vector. Đánh giá cuối cần cố định tham số bằng
tập phát triển rồi báo cáo trên tập người chưa dùng.

## Khả năng chạy và chi phí

| Chỉ số | Kết quả |
| --- | ---: |
| Video hoàn thành | 599/599 |
| Video lỗi | 0 |
| Tổng thời gian trích xuất | 637,4 giây |
| Trung bình | 1,064 giây/video |
| Phân vị 95% thời gian | 1,932 giây/video |
| Số chiều hằng | 0/16 |
| Unit/integration test | 9/9 đạt |

Thời gian được đo tuần tự trên máy phát triển hiện tại, gồm đọc video, tách
vùng người và optical flow, không gồm ghi database.

## Độ phủ phép đo

| Chỉ số | Kết quả |
| --- | ---: |
| Tỷ lệ frame vùng người hợp lệ trung bình | 86,33% |
| Tỷ lệ cặp flow hợp lệ trung bình | 86,64% |
| Trung vị tỷ lệ cặp flow hợp lệ | 91,20% |
| Phân vị 5% tỷ lệ cặp flow hợp lệ | 46,79% |
| Video không có phép đo flow | 0 |
| Video dưới 50% độ phủ flow | 36 |
| Video dưới 80% độ phủ flow | 135 |
| Độ phủ thấp nhất | 4,02% (7/174 cặp) |

Trường hợp thấp nhất là `person22_handwaving_d2.mp4`: quần áo có mức xám gần
nền nên mặt nạ ngoại hình không nối được toàn thân trong phần lớn frame. Điều
này cho thấy độ phủ trung bình tốt nhưng bộ tách vùng hiện tại chưa đủ ổn định
để bỏ qua metadata chất lượng.

## Hiệu quả truy hồi Top-5

| Metric | Loại video truy vấn | Loại mọi video cùng người |
| --- | ---: | ---: |
| Top-1 accuracy | 77,13% | 75,96% |
| Hit rate@5 | 95,99% | 95,33% |
| Precision@5 | 69,85% | 69,05% |
| mAP@5 | 63,38% | 62,26% |
| Precision@5 ngẫu nhiên kỳ vọng | 16,53% | 16,67% |
| Mức tăng Precision@5 so với ngẫu nhiên | 4,23× | 4,14× |

Precision@5 theo lớp trong chế độ loại cùng người:

| Lớp | Precision@5 |
| --- | ---: |
| boxing | 65,40% |
| handclapping | 63,43% |
| handwaving | 75,60% |
| jogging | 66,80% |
| running | 64,60% |
| walking | 78,40% |

Việc loại cùng người chỉ làm Precision@5 giảm khoảng 0,80 điểm phần trăm,
cho thấy kết quả không chủ yếu đến từ việc khớp cùng người. A hiệu quả nhất
với walking và handwaving trong đợt này; running thấp nhất ở Precision@5.

## Phân tích nhầm lẫn

Trong chế độ loại cùng người, nhầm Top-1 tập trung ở hai cụm có chuyển động
toàn thân tương tự:

- 26/100 truy vấn running được xếp jogging đầu tiên;
- 13/100 jogging được xếp running, 11/100 được xếp walking;
- nhóm tại chỗ nhầm lẫn lẫn nhau: 20 boxing thành handclapping, 16
  handclapping thành boxing và 14 thành handwaving.

Đây là hành vi phù hợp với phạm vi thông tin của A: nhóm này giữ tịnh tiến,
hướng, mức và độ ổn định toàn thân nhưng chưa giữ vị trí tay/chân, phối hợp
hai phía hoặc nhịp chi tiết. Vì vậy A có giá trị retrieval rõ ràng nhưng không
thể thay B–F.

## Kết luận hiệu quả

Theo tiêu chí thăm dò, A **có hiệu quả**: Precision@5 cao hơn ngẫu nhiên hơn
bốn lần và vẫn giữ 69,05% khi loại toàn bộ video cùng người. Pipeline cũng
hoàn thành đủ 599 video. Tuy nhiên, 36 video có dưới 50% cặp hợp lệ và phép
đánh giá chưa phải test độc lập. Trước khi chốt hệ thống cuối cùng cần:

1. dùng cờ/tỷ lệ chất lượng khi kết hợp A với các nhóm khác;
2. cải thiện hoặc thay thế phép tách vùng cho người có độ tương phản thấp;
3. cố định phép chuẩn hóa trên tập phát triển và đánh giá theo người chưa dùng;
4. thực hiện ablation A, B, … và các tổ hợp sau khi B–F hoàn thành.

## Kết quả có thể tái tạo

```powershell
$env:PYTHONPATH = "src"
python scripts/extract_feature_a.py data/raw `
  --output outputs/extracted-features/feature-a/all-videos.jsonl `
  --log-file outputs/intermediate-results/feature-a/extraction-all.log

python scripts/evaluate_feature_a.py `
  outputs/extracted-features/feature-a/all-videos.jsonl `
  --output outputs/evaluation/feature-a-evaluation.json
```

Kết quả chi tiết nằm tại:

- `outputs/extracted-features/feature-a/all-videos.jsonl`;
- `outputs/intermediate-results/feature-a/extraction-all.log`;
- `outputs/evaluation/feature-a-evaluation.json`.

Các file trên là output cục bộ bị Git bỏ qua; báo cáo này lưu các số liệu cần
thiết để đối chiếu.
