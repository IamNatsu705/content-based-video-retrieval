# Báo cáo triển khai đặc trưng E

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Phạm vi

Đặc trưng E mô tả **hình dáng chiếm chỗ và phân bố mức xám của vùng người** bằng 48
giá trị. E được giữ thành vector riêng, chưa ghép với A–D/F và chưa ghi vào
PostgreSQL/pgvector. Đặc tả nguồn trong docs 02 không bị sửa.

Toàn bộ phép đo E bắt đầu từ frame ảnh xám đã giải mã, mặt nạ người và hộp bao được
suy ra từ chính chuỗi frame. Tên file, tên thư mục, nhãn hành động, mã người và
metadata có sẵn không tham gia chuẩn hóa ảnh, tạo histogram, điền thiếu hay sinh
vector.

## E bổ sung thông tin gì?

A–D tập trung vào chuyển động toàn thân, chuyển động cục bộ, quan hệ hai phía và
diễn biến thời gian. E trả lời ba câu hỏi tĩnh bổ sung:

1. tại mỗi độ cao, người chiếm bao nhiêu bề ngang của hộp chuẩn hóa;
2. năng lượng mức xám có phân bố khác nhau giữa tám vùng thân thể thô hay không;
3. phân bố sáng–tối tổng thể của các pixel thuộc người có dạng nào.

Vì vậy E có thể phân biệt một số tư thế hoặc ngoại hình mà flow không thể hiện rõ.
Ngược lại, E nhạy với quần áo, ánh sáng, bóng đổ, nền lọt vào mặt nạ và lỗi tách
người. E là tín hiệu bổ sung, không phải mô tả bất biến hoàn toàn theo người hay môi
trường.

## Tín hiệu đầu vào

Với frame ảnh xám gốc $I_t$:

- bộ tách vùng dùng sai khác frame và sai khác với nền cục bộ để tạo mặt nạ người
  $M_t$;
- hộp bao $B_t=(x_t,y_t,w_t,h_t)$ được lấy từ thành phần liên thông đã chọn và làm
  trơn trung vị theo thời gian;
- frame chỉ được dùng cho E khi vùng người hợp lệ và mặt nạ sau chuẩn hóa còn ít
  nhất một pixel.

E là đặc trưng theo **từng frame hợp lệ**, không phải theo cặp frame. FPS vẫn được
decoder xác nhận là 25 theo hợp đồng chung, nhưng không xuất hiện trong công thức E.

Quy tắc này cũng là ranh giới khi so sánh source khác: một triển khai chỉ cấp
`T-1` vị trí hoặc chỉ tính E khi optical flow hợp lệ không tương đương E hiện tại.
Source bên ngoài đã benchmark có sai khác đó và chưa được nhập vào dự án. Xem
[tài liệu đối chiếu](implementation-conformance-notes.md).

## Chuẩn hóa vùng người về 32 × 32

Ảnh và mặt nạ được cắt theo hộp $B_t$, chặn hộp vào biên ảnh, rồi đưa về kích thước
cố định 32 × 32:

$$
J_t=\operatorname{resize}_{linear}(I_t[B_t]),
\qquad
N_t=\operatorname{resize}_{nearest}(M_t[B_t]).
$$

Nội suy tuyến tính cho ảnh xám tránh bậc thang quá mạnh khi thay đổi kích thước.
Mặt nạ dùng nearest-neighbor để không tạo giá trị nửa người/nửa nền; sau resize mặt
nạ tiếp tục là nhị phân. Chuẩn hóa kích thước giúp mọi video có cùng lưới đo và làm
giảm ảnh hưởng của khoảng cách người–camera.

Đổi riêng chiều rộng và chiều cao về 32 có thể làm biến dạng tỷ lệ cơ thể. Đây là
đánh đổi có chủ ý của đặc tả: E ưu tiên tọa độ tương ứng cố định hơn việc bảo toàn tỷ
lệ hình học tuyệt đối.

## 16 chiều chiếu ngang

Chia mặt nạ 32 × 32 thành tám dải ngang, mỗi dải cao bốn pixel. Với dải $b$ và cột
$x$, đặt:

$$
o_{t,b,x}=\mathbf{1}\left[
\sum_{y=4b}^{4b+3}N_t(y,x)>0
\right].
$$

Tỷ lệ bề ngang được chiếm ở frame $t$ là:

$$
p_{t,b}=\frac{1}{32}\sum_{x=0}^{31}o_{t,b,x}.
$$

Phép đo chỉ quan tâm một cột có ít nhất một pixel người hay không. Vì thế nó gần với
bề rộng silhouette tại từng độ cao, ít bị tăng giả chỉ vì một vùng trong cùng cột
dày hơn.

Với tập frame hợp lệ $\mathcal V$, E lưu mean và độ lệch chuẩn tổng thể:

$$
\mu_b=\frac{1}{|\mathcal V|}\sum_{t\in\mathcal V}p_{t,b},
\qquad
\sigma_b=\sqrt{
\frac{1}{|\mathcal V|}\sum_{t\in\mathcal V}(p_{t,b}-\mu_b)^2
}.
$$

Mean giữ bề ngang điển hình; standard deviation giữ mức thay đổi tư thế theo thời
gian. Tám dải × hai thống kê tạo 16 chiều đầu.

## 16 chiều mức xám theo lưới 4 × 2

Chia ảnh 32 × 32 thành bốn hàng và hai cột, tức tám ô 8 × 16. Ảnh được đổi về
$[0,1]$, nhân mặt nạ, rồi chia cho **toàn bộ 128 pixel của ô**:

$$
g_{t,r,c}=\frac{1}{128}
\sum_{(y,x)\in C_{r,c}}
\frac{J_t(y,x)}{255}N_t(y,x).
$$

Không chia riêng cho số pixel người trong ô. Cách chia theo toàn ô là đúng ý nghĩa
“grayscale × mask rồi lấy mean của cell”: giá trị cùng lúc phản ánh mức sáng và mức
chiếm chỗ. Một vùng sáng nhưng chỉ chiếm nửa ô sẽ có giá trị thấp hơn khi lấp đầy ô.

Với mỗi ô, E lưu mean và standard deviation theo các frame hợp lệ giống công thức ở
trên. Tám ô × hai thống kê tạo 16 chiều tiếp theo. Thứ tự ô là từ trên xuống dưới,
trong mỗi hàng từ trái sang phải.

## 16 chiều histogram mức xám

Chỉ các pixel có $N_t=1$ được đưa vào histogram. Miền uint8 được chia thành 16 bin
rộng 16:

```text
[0,16), [16,32), ..., [224,240), [240,256)
```

Đặc tả quy định histogram nhưng không ghi rõ dùng count hay tỷ lệ. Triển khai chọn
**histogram xác suất trên từng frame**:

$$
h_{t,k}=\frac{1}{n_t}
\sum_{y,x}N_t(y,x)
\mathbf{1}[16k\le J_t(y,x)<16(k+1)],
\quad
n_t=\sum_{y,x}N_t(y,x).
$$

Sau đó lấy mean theo thời gian:

$$
\bar h_k=\frac{1}{|\mathcal V|}
\sum_{t\in\mathcal V}h_{t,k}.
$$

Chuẩn hóa từng frame loại ảnh hưởng trực tiếp của số pixel mặt nạ và làm các video
có thể so sánh. Với video có frame hợp lệ, 16 chiều histogram không âm và tổng xấp
xỉ 1; sai số nhỏ chỉ do số thực float32. Không lấy standard deviation histogram vì
đặc tả chỉ cấp 16 chiều cho khối này.

## Thứ tự 48 chiều

Vector E có thứ tự cố định:

1. `0..15`: tám dải chiếu ngang, mỗi dải lưu `[mean, std]`;
2. `16..31`: tám ô lưới theo row-major, mỗi ô lưu `[mean, std]`;
3. `32..47`: mean của 16 bin histogram từ tối đến sáng.

Tên trường ví dụ:

```text
band_0_horizontal_projection_mean
band_0_horizontal_projection_std
...
cell_0_0_masked_gray_mean
cell_0_0_masked_gray_std
...
gray_histogram_bin_0_mean
...
gray_histogram_bin_15_mean
```

## Dữ liệu thiếu và metadata chất lượng

Frame không có vùng người hợp lệ không được đưa vào mean/std và không bị dồn sang
vị trí thời gian khác. Nếu cả video không có frame chuẩn hóa hợp lệ, vector được
điền 0 nhưng các cờ đều là `false`; vì vậy 0 do thiếu dữ liệu được phân biệt với một
phép đo hợp lệ bằng 0.

E lưu ngoài vector:

- số và tỷ lệ frame có vùng người/ảnh chuẩn hóa hợp lệ;
- số và tỷ lệ quan sát cho tám dải và tám ô;
- cờ hợp lệ của ba khối thống kê;
- số mặt nạ trở thành rỗng sau chuẩn hóa;
- mean/min/max tỷ lệ diện tích mặt nạ trong ảnh 32 × 32.

Quality metadata phục vụ giám sát và lọc kết quả, không tự động tham gia khoảng cách
retrieval.

## Quy trình xử lý một video

1. Giải mã toàn bộ frame ảnh xám, xác nhận kích thước nhất quán và 25 FPS.
2. Ước lượng mặt nạ/hộp người chỉ từ chuỗi pixel.
3. Cắt từng vùng hợp lệ; resize ảnh và mặt nạ về 32 × 32.
4. Đo tám tỷ lệ chiếu ngang.
5. Đo tám mean mức xám đã mask với mẫu số là diện tích toàn ô.
6. Tạo histogram xác suất 16 bin từ pixel người.
7. Tổng hợp mean/std theo thời gian và xuất vector 48 chiều.
8. Xuất quality metadata, JSONL, log và hình chẩn đoán.

## Ranh giới nội dung và metadata

`extract_feature_e()` chỉ nhận `GrayVideo`; phép tách vùng, resize và mọi phép đo đều
dùng pixel. Đường dẫn chỉ được `extract_feature_e_from_path()` dùng để mở file và
script dùng để ghi log. Nhãn hành động/mã người chỉ được script đánh giá đọc sau khi
JSONL đã hoàn tất.

Integration test sao chép nguyên byte video sang tên không liên quan rồi xác nhận
vector và quality hoàn toàn không đổi. Đây là kiểm tra trực tiếp rằng tên file/thư
mục không rò vào E.

## Ánh xạ sang mã nguồn

| Khối | Vị trí triển khai |
| --- | --- |
| Cắt và resize ảnh/mask | `normalize_person_frame()` |
| Chiếu, lưới và histogram một frame | `measure_normalized_frame()` |
| Tổng hợp 48 chiều | `summarize_feature_e()` |
| Pipeline một video | `extract_feature_e()` |
| CLI, JSONL, log, hình | `scripts/extract_feature_e.py` |
| Đánh giá retrieval | `scripts/evaluate_feature_e.py` |

## Công việc đã thực hiện

1. Triển khai đủ 48 chiều cùng tên trường ổn định.
2. Giữ ảnh và mặt nạ 32 × 32 trong diagnostics để kiểm tra phép chuẩn hóa.
3. Tách phép đo một frame và tổng hợp thời gian thành các hàm thuần dễ kiểm thử.
4. Thêm quality metadata để phân biệt số 0 thật với số 0 do thiếu dữ liệu.
5. Thêm CLI chạy một file/thư mục, chạy song song, JSONL và log.
6. Tạo hình gồm frame gốc, vùng người chuẩn hóa, hai hệ lưới và histogram.
7. Thêm test công thức nhân tạo, clip KTH thật và bất biến khi đổi tên.
8. Chạy toàn bộ 599 video và đánh giá retrieval độc lập của E.

## Đầu vào, đầu ra và log mẫu

Đầu vào đại diện:

```text
data/raw/handclapping/person01_handclapping_d1.mp4
118 frame, 160 × 120, 25 FPS
```

Lệnh:

```powershell
$env:PYTHONPATH = "src"
python scripts/extract_feature_e.py `
  data/raw/handclapping/person01_handclapping_d1.mp4 `
  --output outputs/extracted-features/feature-e/samples/handclapping.jsonl `
  --log-file outputs/intermediate-results/feature-e/logs/handclapping.log `
  --visualization-dir outputs/intermediate-results/feature-e/visualizations
```

Log mẫu:

```text
ok ...person01_handclapping_d1.mp4 frames=118 normalized=118/118
mask_area=0.4986 histogram=True elapsed=0.238s
done completed=1 failed=0 elapsed=0.295s mean=0.295s/video
```

Ở clip này, tổng 16 bin histogram bằng xấp xỉ 1; ba bin lớn nhất là bin 2
(0,2927), bin 1 (0,2775) và bin 3 (0,1151). Các giá trị chỉ mô tả phân bố pixel
của vùng được tách, không phải màu quần áo thật vì video đầu vào là ảnh xám.

## Hình minh họa

Mỗi hình có:

- hàng trên: frame gốc, mặt nạ xanh và hộp người xanh lam;
- hàng giữa: ảnh người 32 × 32 phóng lớn, tám dải chiếu màu vàng và lưới 4 × 2 màu
  cyan;
- hàng dưới: histogram mức xám trung bình 16 bin của pixel người.

- boxing (artifact cục bộ: `outputs/intermediate-results/feature-e/visualizations/boxing/person01_boxing_d1.png`)
- handclapping (artifact cục bộ: `outputs/intermediate-results/feature-e/visualizations/handclapping/person01_handclapping_d1.png`)
- handwaving (artifact cục bộ: `outputs/intermediate-results/feature-e/visualizations/handwaving/person01_handwaving_d1.png`)
- jogging (artifact cục bộ: `outputs/intermediate-results/feature-e/visualizations/jogging/person01_jogging_d1.png`)
- running (artifact cục bộ: `outputs/intermediate-results/feature-e/visualizations/running/person01_running_d1.png`)
- walking (artifact cục bộ: `outputs/intermediate-results/feature-e/visualizations/walking/person01_walking_d1.png`)
- ca độ phủ thấp 7/175 frame (artifact cục bộ: `outputs/intermediate-results/feature-e/visualizations/low-coverage/handwaving/person22_handwaving_d2.png`)

Hình độ phủ thấp cho thấy chỉ frame đầu trong tám frame lấy mẫu có vùng hợp lệ. Dù
histogram vẫn tính được từ bảy frame, vector này có độ tin cậy thời gian thấp và cần
đọc cùng quality metadata.

## Unit và integration test

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

Bảy test E kiểm tra resize/mặt nạ nhị phân, công thức chiếu, mẫu số toàn ô, bin
histogram, thứ tự mean/std, dữ liệu thiếu, clip KTH thật và bất biến tên file. Sau khi
thêm E, toàn bộ 36 test preprocessing/A–E đều đạt.

## Giới hạn lý thuyết và thực tế

- Resize 32 × 32 làm mất chi tiết nhỏ và làm biến dạng tỷ lệ hộp.
- Phép chiếu chỉ giữ cột có/không, không giữ cấu trúc bên trong silhouette.
- Giá trị ô trộn độ sáng với tỷ lệ chiếm chỗ; hai nguyên nhân không thể tách hoàn
  toàn từ 16 chiều này.
- Histogram bỏ vị trí không gian và nhạy với ánh sáng, quần áo, bóng đổ.
- Mặt nạ sai làm cả ba khối cùng sai; quality chỉ chỉ ra độ phủ, không chứng minh mặt
  nạ đúng.
- Mean/std theo thời gian bỏ thứ tự chi tiết của tư thế.
- E có thể giữ dấu vết ngoại hình người. Việc cross-person tốt hơn all-other trong
  thí nghiệm này một phần do loại các video khác hành động nhưng cùng người khỏi tập
  ứng viên; không được diễn giải thành E bất biến danh tính.

Kết quả toàn dataset nằm trong
[báo cáo đánh giá E](../06-evaluation/feature-e-evaluation.md): 599/599 video hoàn
thành và Precision@5 cross-person đạt 54,42%, so với ngẫu nhiên 16,67%.
