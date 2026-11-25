# Đánh giá đặc trưng B

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Mục tiêu và giao thức

Đợt đánh giá ngày 10/11/2026 kiểm tra ba vấn đề: B có trích xuất đủ 599 video
hay không, phép đo vị trí–hướng–cường độ có đủ độ phủ hay không, và riêng
vector B 120 chiều có hữu ích cho truy hồi hành động hay không. Không có kết
quả nào được ghi vào PostgreSQL hoặc pgvector.

Mỗi chiều B được chuẩn hóa z-score trên 599 vector mà không dùng nhãn. Truy
hồi dùng khoảng cách Euclidean và Top-5. Nhãn hành động và mã người chỉ được
đọc từ đường dẫn sau khi mọi vector đã được tạo xong, chỉ để tính metric. Hai
giao thức được báo cáo:

1. loại chính video truy vấn nhưng giữ video khác của cùng người;
2. loại toàn bộ video cùng người để kiểm tra khả năng khái quát cross-person.

Đây là đánh giá thăm dò, chưa phải test độc lập. Các tham số tiền xử lý đã
được kiểm tra trên dữ liệu này và z-score được ước lượng từ toàn bộ 599
vector. Kết luận cuối cần cố định pipeline trên tập phát triển rồi đánh giá
trên tập người chưa dùng.

## Tính toàn vẹn và chi phí trích xuất

| Chỉ số | Kết quả |
| --- | ---: |
| Video hoàn thành | 599/599 |
| Video lỗi | 0 |
| Kích thước ma trận | 599 × 120 |
| Đường dẫn duy nhất | 599/599 |
| Vector có giá trị không hữu hạn | 0 |
| Số chiều hằng | 0/120 |
| Histogram hợp lệ | 599/599 |
| Tổng 96 bin của histogram hợp lệ | 0,99999998–1,00000002 |
| Thời gian thực toàn lượt, 4 tiến trình | 293,6 giây |
| Tổng thời gian từng tác vụ trong worker | 1.158,3 giây |
| Trung bình từng video trong worker | 1,934 giây |
| Phân vị 95% thời gian từng video | 3,727 giây |
| Unit/integration test toàn bộ | 14/14 đạt |

Tổng thời gian tác vụ lớn hơn thời gian thực vì bốn video được xử lý đồng
thời. Chạy song song chỉ phân phối các video độc lập; thứ tự trường, công thức
và kết quả vector đã được đối chiếu với chạy tuần tự trên 12 clip, với sai
khác tuyệt đối lớn nhất bằng 0.

## Độ phủ phép đo

| Chỉ số | Kết quả |
| --- | ---: |
| Tỷ lệ frame vùng người hợp lệ trung bình | 86,33% |
| Tỷ lệ cặp flow hợp lệ trung bình | 86,64% |
| Trung vị tỷ lệ cặp flow hợp lệ | 91,20% |
| Phân vị 5% tỷ lệ cặp flow hợp lệ | 46,79% |
| Video không có histogram hợp lệ | 0 |
| Video dưới 50% độ phủ flow | 36 |
| Video dưới 80% độ phủ flow | 135 |
| Độ phủ quan sát trung bình trên 12 ô | 82,13% |
| Độ phủ flow thấp nhất | 4,02% (7/174 cặp) |

Ca thấp nhất là `person22_handwaving_d2.mp4`. Quần áo/người có mức xám gần
nền ở nhiều frame nên mặt nạ ngoại hình không tạo được vùng người hợp lệ.
Hình low-coverage (artifact cục bộ: `outputs/intermediate-results/feature-b/visualizations/low-coverage/handwaving/person22_handwaving_d2.png`)
cho thấy lưới và hộp chỉ xuất hiện ở frame hợp lệ đầu tiên trong tám frame
mẫu. Đây là lý do phải giữ `motion_pair_ratio`, số quan sát từng ô và các cờ
hợp lệ ngoài vector; số 0 không được tự diễn giải là đứng yên.

## Hiệu quả truy hồi Top-5

| Metric | Loại video truy vấn | Loại mọi video cùng người |
| --- | ---: | ---: |
| Top-1 accuracy | 85,98% | 87,81% |
| Hit rate@5 | 97,83% | 97,66% |
| Precision@5 | 79,73% | 80,23% |
| mAP@5 | 75,44% | 76,43% |
| Precision@5 ngẫu nhiên kỳ vọng | 16,53% | 16,67% |
| Mức tăng Precision@5 so với ngẫu nhiên | 4,82× | 4,81× |

Precision@5 theo lớp trong giao thức cross-person:

| Lớp | Precision@5 |
| --- | ---: |
| boxing | 87,80% |
| handclapping | 85,05% |
| handwaving | 95,40% |
| jogging | 72,40% |
| running | 59,80% |
| walking | 81,00% |

Cross-person không làm kết quả giảm trong đợt này; Precision@5 tăng nhẹ
0,50 điểm phần trăm. Điều đó cho thấy điểm số không phụ thuộc vào việc giữ
ứng viên cùng người, nhưng không tự chứng minh hoàn toàn không có dấu hiệu
ngoại hình: cần test người chưa thấy để kết luận mạnh hơn.

So với A trên cùng giao thức thăm dò, B tăng Precision@5 cross-person từ
69,05% lên 80,23%. Chênh lệch này phù hợp với vai trò của B: ngoài tịnh tiến
toàn thân, B giữ vị trí, hướng và cường độ cử động tương đối. Đây là so sánh
mô tả, chưa có kiểm định thống kê và chưa phải kết quả held-out.

## Phân tích nhầm lẫn

Trong giao thức cross-person, nhóm hành động tại chỗ được tách khá tốt:
Top-1 đúng 94/100 boxing, 92/99 handclapping và 96/100 handwaving. Nhầm lẫn
lớn nhất vẫn nằm giữa hai kiểu vận động toàn thân:

- 26/100 truy vấn running được xếp jogging đầu tiên;
- 7/100 jogging được xếp running và 9/100 được xếp walking;
- 6/100 walking được xếp jogging và 3/100 được xếp running.

B gộp histogram theo cả video nên không giữ thứ tự pha hay chu kỳ. Hướng và
cường độ cử động chân của jogging/running có thể gần nhau sau chuẩn hóa theo
chiều cao; nhịp và diễn biến thời gian thuộc vai trò chính của D. Vì vậy kết
quả này cho thấy B hữu ích rõ ràng nhưng chưa đủ để thay thế các nhóm còn lại.

## Kết luận hiệu quả

Theo tiêu chí thăm dò, B **có hiệu quả**: hoàn thành đủ 599 video, không có
chiều hằng, và Precision@5 cross-person cao hơn ngẫu nhiên 4,81 lần. B đặc
biệt tốt với handwaving và nhóm hành động tại chỗ. Hạn chế chính là 36 video
có dưới 50% cặp hợp lệ và running vẫn dễ nhầm với jogging.

Các bước cần giữ cho giai đoạn kết hợp sau này:

1. giữ B thành vector riêng và giữ quality metadata bên cạnh;
2. không dùng nhãn/mã người để bù thiếu, chuẩn hóa hoặc điều chỉnh trọng số;
3. cải thiện phép tách vùng cho người có độ tương phản thấp;
4. đánh giá held-out theo người và làm ablation trước khi chọn trọng số A–F;
5. dùng D để kiểm tra mức cải thiện của thông tin nhịp/thứ tự đối với
   jogging và running.

## Kết quả có thể tái tạo

```powershell
$env:PYTHONPATH = "src"
python scripts/extract_feature_b.py data/raw `
  --output outputs/extracted-features/feature-b/all-videos.jsonl `
  --log-file outputs/intermediate-results/feature-b/extraction-all.log `
  --workers 4

python scripts/evaluate_feature_b.py `
  outputs/extracted-features/feature-b/all-videos.jsonl `
  --output outputs/evaluation/feature-b-evaluation.json
```

Kết quả chi tiết nằm tại:

- `outputs/extracted-features/feature-b/all-videos.jsonl`;
- `outputs/intermediate-results/feature-b/extraction-all.log`;
- `outputs/evaluation/feature-b-evaluation.json`;
- `outputs/intermediate-results/feature-b/visualizations/`.

Các file trên là output cục bộ bị Git bỏ qua; báo cáo này lưu các số liệu cần
thiết để đối chiếu.
