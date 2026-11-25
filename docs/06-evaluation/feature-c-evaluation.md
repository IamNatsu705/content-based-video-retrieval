# Đánh giá đặc trưng C

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Mục tiêu và giao thức

Đợt đánh giá ngày 13/11/2026 kiểm tra khả năng chạy toàn bộ dataset, độ phủ
và hiệu quả truy hồi độc lập của vector C 24 chiều. Không có dữ liệu nào được
ghi vào PostgreSQL hoặc pgvector.

Mỗi chiều C được chuẩn hóa z-score trên 599 vector, không dùng nhãn trong
chuẩn hóa. Truy hồi dùng khoảng cách Euclidean và Top-5. Nhãn hành động và mã
người chỉ được đọc từ đường dẫn sau khi file vector đã hoàn tất, chỉ để tính
metric. Hai giao thức gồm:

1. loại chính video truy vấn nhưng giữ video khác của cùng người;
2. loại toàn bộ video cùng người để đánh giá cross-person.

Đây là đánh giá thăm dò trên toàn dataset, chưa phải test độc lập. Các tham
số tách vùng/flow đã được xem trên dữ liệu này và z-score dùng toàn bộ 599
vector. Kết luận cuối cần cố định pipeline trên tập phát triển và báo cáo trên
tập người chưa dùng.

## Tính toàn vẹn và chi phí trích xuất

| Chỉ số | Kết quả |
| --- | ---: |
| Video hoàn thành | 599/599 |
| Video lỗi | 0 |
| Kích thước ma trận | 599 × 24 |
| Đường dẫn duy nhất | 599/599 |
| Vector có giá trị không hữu hạn | 0 |
| Số chiều hằng | 0/24 |
| Thời gian thực toàn lượt, 4 tiến trình | 214,9 giây |
| Tổng thời gian từng tác vụ trong worker | 852,0 giây |
| Trung bình từng video trong worker | 1,422 giây |
| Phân vị 95% thời gian từng video | 2,576 giây |
| Unit/integration test toàn bộ | 20/20 đạt |

Tổng thời gian tác vụ lớn hơn thời gian thực vì bốn video được xử lý đồng
thời. Đối chiếu 12 clip cho thấy chạy song song và tuần tự tạo vector/quality
giống hệt, sai khác tuyệt đối lớn nhất bằng 0.

## Độ phủ và tính xác định

| Chỉ số | Kết quả |
| --- | ---: |
| Tỷ lệ frame vùng người hợp lệ trung bình | 86,33% |
| Tỷ lệ cặp flow hợp lệ trung bình | 86,64% |
| Trung vị tỷ lệ cặp flow hợp lệ | 91,20% |
| Phân vị 5% tỷ lệ cặp flow hợp lệ | 46,79% |
| Video dưới 50% độ phủ flow | 36 |
| Video dưới 80% độ phủ flow | 135 |
| Tỷ lệ diện tích mặt nạ hỗ trợ trung bình | 71,22% |
| Tương quan xác định | 3.582/3.594 (99,67%) |
| Video có ít nhất một tương quan không xác định | 7 |
| Độ phủ flow thấp nhất | 4,02% (7/174 cặp) |

Tỷ lệ diện tích hỗ trợ trung bình theo hàng từ trên xuống là 61,12%, 80,93%,
78,78%, 72,58%, 70,73% và 63,19%. Hai hàng biên có độ phủ thấp hơn vì mặt nạ
người thường hẹp ở đầu và chân.

Mười hai tương quan không xác định tập trung ở các hàng trên của bảy video;
độ lệch chuẩn hoạt động của ít nhất một phía gần 0. Các chiều đó được điền 0
nhưng `correlation_valid=false`, nên không bị hiểu nhầm thành tương quan hợp
lệ bằng 0.

Ca độ phủ thấp nhất là `person22_handwaving_d2.mp4`. Quần áo/người gần mức
xám nền khiến mặt nạ chỉ hợp lệ ở 7/174 cặp. Hình low-coverage (artifact cục bộ: `outputs/intermediate-results/feature-c/visualizations/low-coverage/handwaving/person22_handwaving_d2.png`)
cho thấy hộp/lưới chỉ xuất hiện ở frame hợp lệ đầu tiên trong tám frame mẫu.

## Hiệu quả truy hồi Top-5

| Metric | Loại video truy vấn | Loại mọi video cùng người |
| --- | ---: | ---: |
| Top-1 accuracy | 65,61% | 67,11% |
| Hit rate@5 | 89,48% | 90,32% |
| Precision@5 | 60,07% | 60,23% |
| mAP@5 | 52,81% | 53,14% |
| Precision@5 ngẫu nhiên kỳ vọng | 16,53% | 16,67% |
| Mức tăng Precision@5 so với ngẫu nhiên | 3,63× | 3,61× |

Precision@5 theo lớp trong giao thức cross-person:

| Lớp | Precision@5 |
| --- | ---: |
| boxing | 72,60% |
| handclapping | 57,58% |
| handwaving | 74,20% |
| jogging | 45,80% |
| running | 41,80% |
| walking | 69,40% |

Loại ứng viên cùng người không làm giảm kết quả: Precision@5 tăng nhẹ 0,17
điểm phần trăm. Điều này cho thấy metric không dựa vào việc giữ clip cùng
người, nhưng chưa thay thế được đánh giá held-out theo người.

C đứng riêng thấp hơn A (69,05%) và B (80,23%) ở Precision@5 cross-person.
Điều này không trái mục tiêu thiết kế: C chỉ giữ cân bằng, tương quan và hướng
vào/ra giữa hai nửa, còn A/B giữ tịnh tiến, vị trí, hướng và cường độ rộng hơn.
C cần được đánh giá thêm bằng ablation khi kết hợp, không nên chọn trọng số chỉ
từ điểm độc lập này.

## Phân tích nhầm lẫn

Trong giao thức cross-person:

- boxing đúng Top-1 ở 77/100 truy vấn, handwaving 74/100;
- 21/99 handclapping bị xếp handwaving và 9/99 bị xếp boxing;
- jogging/running/walking tiếp tục nhầm lẫn: 14 jogging thành running, 23
  jogging thành walking; 19 running thành jogging và 20 thành walking.

Các hành động vận động toàn thân có thể có quan hệ hai phía tương tự dù khác
tốc độ và nhịp. C cũng gộp mean/correlation trên toàn video, không giữ thứ tự
pha. Bởi vậy C có tín hiệu retrieval rõ ràng so với ngẫu nhiên nhưng không đủ
để phân biệt độc lập mọi lớp; D sẽ bổ sung nhịp và diễn biến thời gian.

## Kết luận hiệu quả

Theo tiêu chí thăm dò, C **có hiệu quả nhưng mang tính bổ sung**: hoàn thành
599/599 video, không có chiều hằng, 99,67% tương quan xác định và Precision@5
cross-person cao hơn ngẫu nhiên 3,61 lần. Điểm yếu chính là độ phủ vùng người
ở 36 clip và khả năng phân biệt jogging/running khi chỉ dùng quan hệ hai phía.

Các yêu cầu cho giai đoạn sau:

1. giữ C thành vector riêng cùng quality metadata;
2. không dùng nhãn/mã người để bù tương quan thiếu hoặc điều chỉnh vector;
3. đánh giá held-out theo người;
4. thực hiện ablation `B`, `C`, `B+C` và sau đó `A+B+C` trước khi chọn trọng
   số;
5. dùng D để đo phần cải thiện từ nhịp/thứ tự thời gian.

## Kết quả có thể tái tạo

```powershell
$env:PYTHONPATH = "src"
python scripts/extract_feature_c.py data/raw `
  --output outputs/extracted-features/feature-c/all-videos.jsonl `
  --log-file outputs/intermediate-results/feature-c/extraction-all.log `
  --workers 4

python scripts/evaluate_feature_c.py `
  outputs/extracted-features/feature-c/all-videos.jsonl `
  --output outputs/evaluation/feature-c-evaluation.json
```

Kết quả chi tiết nằm tại:

- `outputs/extracted-features/feature-c/all-videos.jsonl`;
- `outputs/intermediate-results/feature-c/extraction-all.log`;
- `outputs/evaluation/feature-c-evaluation.json`;
- `outputs/intermediate-results/feature-c/visualizations/`.

Các output trên bị Git bỏ qua; báo cáo này lưu số liệu cần thiết để đối chiếu.
