# Đánh giá đặc trưng E

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Mục tiêu và phạm vi

Báo cáo đánh giá riêng vector E 48 chiều, chưa ghép A–D/F và chưa lưu pgvector.
Ba câu hỏi chính là:

1. pipeline có trích được E ổn định trên toàn bộ dataset không;
2. mặt nạ/ảnh chuẩn hóa có đủ độ phủ và histogram có đúng bất biến tổng bằng 1
   không;
3. chỉ riêng E có tạo thứ hạng hành động tốt hơn baseline ngẫu nhiên hay không.

File số liệu máy đọc được nằm tại
report.json (artifact cục bộ: `outputs/evaluation/feature-e/report.json`). Vector đầy đủ nằm ở
all.jsonl (artifact cục bộ: `outputs/extracted-features/feature-e/all.jsonl`), còn log toàn bộ
nằm ở
extraction-all.log (artifact cục bộ: `outputs/intermediate-results/feature-e/extraction-all.log`).

## Thiết lập

- Dataset cục bộ: 599 clip KTH, sáu hành động.
- Video: ảnh xám 160 × 120, 25 FPS.
- Vector: 48 chiều E cho mỗi video.
- Khoảng cách: Euclidean sau khi z-score từng chiều E trên toàn bộ 599 vector.
- Chiều có độ lệch chuẩn không đáng kể sẽ được đặt 0 sau chuẩn hóa; thực tế không có
  chiều hằng.
- Nhãn hành động và mã người chỉ được đọc từ đường dẫn **sau khi trích xuất hoàn
  tất**, phục vụ tính metric; chúng không tham gia vector hay z-score.

Z-score toàn dataset không dùng nhãn nhưng là thiết lập đánh giá transductive. Khi
đưa vào hệ thống có train/query tách biệt, mean và standard deviation phải được fit
trên tập tham chiếu rồi cố định cho query mới.

## Hai giao thức retrieval

Mỗi video lần lượt làm query, chính nó luôn bị loại:

1. **All-other:** giữ mọi video còn lại làm ứng viên.
2. **Cross-person:** loại thêm mọi video có cùng mã người với query.

Với top 5, báo cáo:

- Top-1 accuracy;
- Hit@5: có ít nhất một kết quả cùng hành động;
- Precision@5;
- mAP@5;
- Precision@5 kỳ vọng khi chọn ngẫu nhiên trong đúng tập ứng viên của từng query.

Cross-person kiểm tra khả năng chuyển sang người khác và giảm việc một query tìm
video cùng người/quần áo. Tuy nhiên all-other còn chứa các video khác hành động của
cùng người; với một đặc trưng ngoại hình như E, chúng có thể là false positive mạnh.
Do đó cross-person cao hơn all-other trong thí nghiệm này không phải nghịch lý và
không chứng minh E bất biến danh tính.

## Tính toàn vẹn đầu ra

| Kiểm tra | Kết quả |
| --- | ---: |
| Video hoàn thành | 599/599 |
| Số chiều mỗi vector | 48 |
| Chiều hằng trên dataset | 0 |
| Video không có histogram hợp lệ | 0 |
| Tổng histogram trung bình | 0,999999994 |
| Sai số tuyệt đối lớn nhất của tổng so với 1 | 2,64 × 10⁻⁷ |

Kết quả xác nhận quy ước histogram xác suất được giữ trên toàn dataset. Sai số tổng
chỉ ở mức float32.

## Độ phủ và chất lượng vùng người

| Chỉ số | Giá trị |
| --- | ---: |
| Tỷ lệ frame có vùng người trung bình | 86,33% |
| Tỷ lệ frame chuẩn hóa hợp lệ trung bình | 86,24% |
| Trung vị tỷ lệ frame chuẩn hóa | 90,56% |
| Phân vị 5% | 46,30% |
| Nhỏ nhất | 4,00% |
| Video dưới 80% | 151 |
| Video dưới 50% | 37 |
| Diện tích mặt nạ chuẩn hóa trung bình | 52,00% |
| Mean diện tích nhỏ nhất/lớn nhất theo video | 22,74% / 81,88% |

Chênh lệch giữa độ phủ vùng người và ảnh chuẩn hóa chỉ khoảng 0,09 điểm phần trăm,
cho thấy resize hiếm khi làm mất hoàn toàn một mặt nạ đã hợp lệ. Nút thắt chính vẫn
là bước tách người.

Ca thấp nhất là
`handwaving/person22_handwaving_d2.mp4`: chỉ 7/175 frame (4%) hợp lệ. Hình
chẩn đoán độ phủ thấp (artifact cục bộ: `outputs/intermediate-results/feature-e/visualizations/low-coverage/handwaving/person22_handwaving_d2.png`)
cho thấy nhiều frame nhìn rõ người nhưng bộ tách vùng không chấp nhận. Vector vẫn hữu
hạn và histogram vẫn tổng bằng 1, nhưng 48 chiều chỉ đại diện cho bảy quan sát; khi
vận hành cần đọc `normalized_frame_ratio` cùng khoảng cách.

## Hiệu năng

| Chỉ số | Giá trị |
| --- | ---: |
| Tổng thời gian từng record | 181,44 s |
| Trung bình mỗi video | 0,303 s |
| Phân vị 95% | 0,528 s |
| Wall-clock chạy 4 process | 46,28 s |

Tổng thời gian record là tổng thời gian đo bên trong từng worker; wall-clock nhỏ hơn
do bốn process chạy song song. Số liệu bao gồm giải mã, tách vùng và trích E, không
bao gồm đánh giá retrieval.

## Kết quả retrieval tổng thể

| Metric | All-other | Cross-person |
| --- | ---: | ---: |
| Top-1 accuracy | 49,58% | 64,77% |
| Hit@5 | 93,49% | 94,99% |
| Precision@5 | 49,18% | 54,42% |
| mAP@5 | 37,87% | 45,10% |
| Random Precision@5 | 16,53% | 16,67% |
| Lift Precision@5 / random | 2,98× | 3,27× |

E độc lập vượt rõ baseline ngẫu nhiên ở cả hai giao thức. Hit@5 gần 95% cho thấy
phần lớn query có ít nhất một hàng xóm đúng lớp, nhưng Precision@5 thấp hơn đáng kể:
E thường tìm được một kết quả đúng song chưa tạo được cụm năm kết quả hoàn toàn sạch.

## Precision@5 theo hành động

| Hành động | All-other | Cross-person |
| --- | ---: | ---: |
| boxing | 56,40% | 55,60% |
| handclapping | 56,77% | 58,79% |
| handwaving | 69,80% | 72,60% |
| jogging | 29,60% | 37,40% |
| running | 35,20% | 43,80% |
| walking | 47,40% | 58,40% |

Handwaving tốt nhất vì vùng tay mở rộng làm thay đổi rõ projection và lưới mức xám.
Ba hành động di chuyển thân người khó hơn, đặc biệt jogging, vì E lấy mean/std của
tư thế và phân bố sáng–tối nhưng không giữ hướng/tốc độ flow.

## Phân tích nhầm lẫn Top-1 cross-person

- handwaving đúng 83/100 query, cao nhất.
- boxing đúng 70/100; nhầm nhiều nhất sang handclapping (23).
- handclapping đúng 65/99; nhầm boxing 19 và handwaving 12.
- jogging đúng 50/100; nhầm running 24 và walking 26.
- running đúng 48/100; nhầm jogging 29 và walking 21.
- walking đúng 72/100; nhầm jogging 19 và running 8.

Hai cụm nhầm chính phù hợp giới hạn của E: các hoạt động tay có silhouette/độ sáng
thân trên gần nhau, còn walking–jogging–running khác chủ yếu ở động học mà E không
mã hóa trực tiếp.

## Unit và integration test

Bảy test E bao phủ:

1. resize 32 × 32 và giữ mặt nạ nhị phân;
2. tỷ lệ cột của tám dải;
3. mean mức xám dùng diện tích toàn ô làm mẫu số;
4. histogram 16 bin được chuẩn hóa;
5. thứ tự mean/std và quality metadata;
6. điền 0 có cờ khi thiếu dữ liệu;
7. clip KTH thật và bất biến khi đổi tên file.

Lệnh toàn bộ:

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

Kết quả: 36/36 test preprocessing và A–E đều đạt.

## Kết luận

Feature E đã đạt tiêu chí kỹ thuật: đủ 48 chiều, hữu hạn, không dùng metadata để sinh
vector, trích thành công 599/599 clip và có kiểm tra histogram/quality riêng. Về hiệu
quả, Precision@5 cross-person 54,42% cao hơn ngẫu nhiên 3,27 lần nhưng thấp hơn nhóm
chuyển động D đã đánh giá trước đó. Điều này phù hợp vai trò **bổ sung hình dáng–mức
xám**, không thay thế đặc trưng động học.

Khi kết hợp các nhóm sau này, nên chuẩn hóa từng nhóm riêng và đánh giá ablation để
tránh 48 chiều E lấn át hoặc bị lấn át chỉ vì thang đo. Các video độ phủ thấp cần được
lọc/cảnh báo bằng quality metadata, không được hiểu số 0 như một quan sát thật.
