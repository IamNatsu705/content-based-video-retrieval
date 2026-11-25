# Đánh giá đặc trưng F

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Mục tiêu và phạm vi

Báo cáo đánh giá riêng vector F 32 chiều, chưa ghép A–E và chưa lưu pgvector. Các
câu hỏi chính:

1. phép đo ngoại vi có chạy ổn định trên toàn bộ dataset không;
2. việc cắt miền ở biên ảnh và dữ liệu thiếu theo từng ô thể hiện ra sao;
3. chỉ riêng F có tạo thứ hạng hành động tốt hơn ngẫu nhiên hay không.

Số liệu máy đọc được nằm tại
report.json (artifact cục bộ: `outputs/evaluation/feature-f/report.json`), vector đầy đủ tại
all.jsonl (artifact cục bộ: `outputs/extracted-features/feature-f/all.jsonl`), và log tại
extraction-all.log (artifact cục bộ: `outputs/intermediate-results/feature-f/extraction-all.log`).

## Thiết lập

- Dataset: 599 clip KTH, sáu hành động.
- Video: ảnh xám 160 × 120, 25 FPS.
- Vector: 32 chiều F riêng cho mỗi video.
- Khoảng cách: Euclidean sau z-score từng chiều trên 599 vector.
- Không có chiều hằng; cả 32 chiều tham gia khoảng cách.
- Nhãn hành động và mã người chỉ được đọc sau khi vector đã được xuất, chỉ để tính
  metric.

Đây là đánh giá **thăm dò transductive** vì mean/std z-score được fit trên toàn bộ
dataset dù không dùng nhãn. Khi triển khai train/query, tham số chuẩn hóa phải được
fit trên tập tham chiếu và cố định cho query mới.

## Giao thức retrieval

Mỗi video làm query và bị loại khỏi ứng viên:

1. **All-other:** giữ mọi video khác.
2. **Cross-person:** loại thêm video cùng mã người.

Báo cáo Top-1, Hit@5, Precision@5, mAP@5 và Precision@5 kỳ vọng khi chọn ngẫu nhiên
trong đúng tập ứng viên của từng query.

## Tính toàn vẹn và miền giá trị

| Kiểm tra | Kết quả |
| --- | ---: |
| Video hoàn thành | 599/599 |
| Số chiều | 32 |
| Chiều hằng | 0 |
| Mean nhỏ nhất/lớn nhất | 0 / 0,6913 |
| Standard deviation nhỏ nhất/lớn nhất | 0 / 0,3444 |
| Thống kê ô hợp lệ | 9.584/9.584 |

Các mean nằm trong $[0,1]$ đúng định nghĩa tỷ lệ. Standard deviation cũng hữu hạn và
không vượt giới hạn lý thuyết 0,5 của biến trong $[0,1]$. Số 0 có thể là phép đo
thật; cờ quality phân biệt với dữ liệu thiếu.

## Độ phủ

| Chỉ số | Giá trị |
| --- | ---: |
| Tỷ lệ frame có vùng người trung bình | 86,33% |
| Tỷ lệ cặp đủ điều kiện F trung bình | 86,83% |
| Tỷ lệ cặp F hợp lệ trung bình | 86,83% |
| Trung vị tỷ lệ cặp F | 91,30% |
| Phân vị 5% | 46,79% |
| Nhỏ nhất | 4,02% |
| Video dưới 80% | 129 |
| Video dưới 50% | 36 |
| Tỷ lệ quan sát trung bình trên mọi ô | 81,59% |
| Cặp bị loại vì $h_t<16$ | 0 |
| Video thiếu hoàn toàn thống kê của ít nhất một ô | 0 |
| Phần giao nhỏ nhất còn hợp lệ | 3 pixel |

Tỷ lệ theo ô thấp hơn tỷ lệ cặp F vì một cặp có thể hợp lệ nhưng một số ô nằm hoàn
toàn ngoài ảnh. Đây là hệ quả mong muốn của việc chia lưới trước khi clip, không phải
do dồn lại các ô.

Không có cặp hộp thấp hơn 16 pixel vì bộ tách vùng dùng chung đã yêu cầu chiều cao
tối thiểu 20 pixel. Nhánh $h_t<16$ vẫn được triển khai và kiểm thử để giữ đúng hợp
đồng khi nguồn hộp thay đổi.

Ca độ phủ thấp nhất là
`handwaving/person22_handwaving_d2.mp4`, chỉ 7/174 cặp (4,02%). Xem
hình chẩn đoán (artifact cục bộ: `outputs/intermediate-results/feature-f/visualizations/low-coverage/handwaving/person22_handwaving_d2.png`).
Vector vẫn hữu hạn nhưng chỉ đại diện bảy quan sát.

Phần giao nhỏ nhất, ba pixel ở ô số 3, xuất hiện trong
`walking/person10_walking_d2.mp4`. Hình mép ảnh (artifact cục bộ: `outputs/intermediate-results/feature-f/visualizations/clipped-edge/walking/person10_walking_d2.png`)
cho thấy người đi ra khỏi khung và các cột ngoài của lưới bị cắt đúng vị trí thay vì
co giãn vào ảnh. Tỷ lệ từ ô quá nhỏ có thể dao động mạnh; số pixel giao được lưu để
hệ thống sau này đặt cảnh báo nếu cần.

## Hiệu năng

| Chỉ số | Giá trị |
| --- | ---: |
| Tổng thời gian record | 169,61 s |
| Trung bình mỗi video | 0,283 s |
| Phân vị 95% | 0,478 s |
| Wall-clock bốn process | 43,28 s |

Thời gian bao gồm giải mã, tách vùng và F. Tổng record là tổng thời gian trong các
worker; wall-clock nhỏ hơn do chạy song song.

## Kết quả retrieval tổng thể

| Metric | All-other | Cross-person |
| --- | ---: | ---: |
| Top-1 accuracy | 69,12% | 71,62% |
| Hit@5 | 95,49% | 96,49% |
| Precision@5 | 62,44% | 63,14% |
| mAP@5 | 54,05% | 54,85% |
| Random Precision@5 | 16,53% | 16,67% |
| Lift Precision@5 / random | 3,78× | 3,79× |

F độc lập vượt rõ baseline ngẫu nhiên. Chênh lệch nhỏ giữa hai giao thức cho thấy
kết quả không phụ thuộc mạnh vào việc giữ video cùng người trong tập ứng viên, dù
đây chưa phải bằng chứng bất biến danh tính.

## Precision@5 theo hành động

| Hành động | All-other | Cross-person |
| --- | ---: | ---: |
| boxing | 55,80% | 53,40% |
| handclapping | 67,07% | 67,68% |
| handwaving | 86,20% | 86,40% |
| jogging | 47,00% | 48,80% |
| running | 47,80% | 50,60% |
| walking | 70,80% | 72,00% |

Handwaving cao nhất: thay đổi tay lan rõ sang các ô trên và hai bên. Walking cũng
tốt vì vùng chân và nền lân cận đổi có cấu trúc khác. Jogging/running vẫn khó phân
biệt do F không giữ hướng, quỹ đạo hoặc nhịp chi tiết.

## Nhầm lẫn Top-1 cross-person

- boxing đúng 67/100, nhầm nhiều nhất sang handclapping (23) và handwaving (9);
- handclapping đúng 75/99, nhầm boxing 15 và handwaving 9;
- handwaving đúng 89/100;
- jogging đúng 60/100, nhầm running 16 và walking 24;
- running đúng 58/100, nhầm jogging 28 và walking 13;
- walking đúng 80/100, nhầm jogging 16.

Hai cụm nhầm chính vẫn là nhóm tay và nhóm di chuyển. F cải thiện khả năng nhận biết
phạm vi chuyển động nhưng không thay thế các nhóm flow/temporal.

## Unit và integration test

Tám test F kiểm tra:

1. công thức vùng mở rộng;
2. chia lưới trước khi giao ảnh;
3. ánh xạ tâm pixel không chồng lặp;
4. ngưỡng nghiêm ngặt `>12` tại cùng tọa độ;
5. hộp thấp hơn 16 là dữ liệu thiếu;
6. tập quan sát riêng và mean/std từng ô;
7. clip KTH thật;
8. bất biến khi đổi tên file.

Lệnh:

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

Kết quả: 44/44 test preprocessing và A–F đều đạt.

## Kết luận

F đã đạt yêu cầu kỹ thuật: vector riêng 32 chiều, chỉ dùng pixel/hộp suy ra từ video,
599/599 clip thành công, dữ liệu thiếu theo từng ô được tách khỏi vector và có hình
minh họa cả ca tốt, độ phủ thấp, cắt mép.

Precision@5 cross-person 63,14% cao hơn ngẫu nhiên 3,79 lần, cho thấy thay đổi ngoại
vi có giá trị bổ sung rõ. Tuy nhiên metric này chưa phải kết quả held-out và F nhạy
với nền/bóng/rung camera. Khi kết hợp sáu nhóm cần chuẩn hóa riêng, đánh giá ablation
và không dùng quality metadata như tín hiệu nhãn ngầm.
