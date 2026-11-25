# Báo cáo triển khai đặc trưng B

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Phạm vi

Đặc trưng B mô tả **vị trí, hướng và cường độ cử động tương đối với thân**
bằng 120 giá trị. B được lưu thành vector riêng, chưa ghép với A hoặc C–F và
chưa ghi vào PostgreSQL/pgvector. Công thức nguồn trong mục 02 không bị sửa.

Mọi giá trị B được tính từ pixel, mặt nạ, hộp người và optical flow của chính
video. Tên file, thư mục hành động, mã người và nhãn không tham gia tách vùng,
tính flow, điền thiếu, chuẩn hóa histogram hoặc tạo vector.

## Câu hỏi mà B trả lời

A giữ dịch chuyển toàn thân; B trả lời câu hỏi chi tiết hơn: **sau khi loại
chuyển động chung của thân, phần nào trong vùng người đang cử động, theo hướng
nào và mạnh đến đâu?**

Hai video có thể cùng gần như đứng tại chỗ nhưng khác rõ ở vị trí cử động.
Chuyển động tập trung ở các hàng trên khác chuyển động ở các hàng dưới;
chuyển động một phía khác chuyển động phân bố hai phía. B giữ bố cục này mà
không cần nhận dạng khớp, tay hay chân. Các ví dụ hành động chỉ diễn giải ý
nghĩa; nhãn không đi vào vector.

## Ký hiệu và quan hệ với A

Với cặp frame $I_t,I_{t+1}$:

- $M_t$ là mặt nạ người và $\Omega_t=(x_t,y_t,w_t,h_t)$ là hộp bao;
- $f_t(p)$ là optical flow dày tại pixel $p$;
- $g_t$ là trung vị flow vùng giữa thân, dùng cùng định nghĩa với A;
- $H_t=\max(h_t,12)$.

A giữ chuyển động thân so với nền:

$$
a_t=\frac{g_t-c_t}{H_t}.
$$

B loại chuyển động thân khỏi từng pixel tiền cảnh:

$$
r_t(p)=\frac{f_t(p)-g_t}{H_t},\qquad p\in M_t.
$$

Phép trừ $g_t$ có ý nghĩa quan trọng. Nếu người đi ngang ảnh, phần lớn pixel
cơ thể cùng có một thành phần dịch chuyển chung. Giữ nguyên $f_t$ sẽ làm mọi
ô chủ yếu mô tả hướng đi của cả người—thông tin đã có ở A. $r_t$ làm nổi bật
tay/chân hoặc phần người chuyển động khác với thân. Chia $H_t$ giảm phụ thuộc
vào kích thước người trong ảnh.

## Tại sao dùng lưới 6 × 2

Hộp $\Omega_t$ được chia trong hệ tọa độ tương đối thành sáu hàng và hai cột.
Với pixel $(x,y)$, chỉ số ô là:

$$
b_y=\min\left(5,\left\lfloor6\frac{y-y_t}{h_t}\right\rfloor\right),
\qquad
b_x=\min\left(1,\left\lfloor2\frac{x-x_t}{w_t}\right\rfloor\right).
$$

Lưới bám theo hộp người thay vì tọa độ ảnh, nên người dịch chuyển sang vị trí
khác vẫn có phần trên/dưới và trái/phải tương ứng. Sáu hàng giữ độ phân giải
dọc cao hơn vì khác biệt giữa vùng đầu–tay–thân–chân quan trọng; hai cột giữ
quan hệ hai phía nhưng tránh tạo quá nhiều ô rỗng ở video 160 × 120.

Các ô chỉ là vùng hình học. `row_0` không được khẳng định là đầu và `row_5`
không tự động là bàn chân; hệ thống không thực hiện pose estimation.

## Histogram hướng 96 chiều

### Tâm hướng

Với $r=(r_x,r_y)$, đặt:

$$
m=\|r\|,\qquad
\theta=\operatorname{atan2}(r_y,r_x)\pmod{2\pi}.
$$

Tám tâm hướng cách nhau 45°: 0°, 45°, 90°, 135°, 180°, 225°, 270° và
315°. Theo hệ tọa độ ảnh, 0° hướng sang phải và 90° hướng xuống dưới.

### Phân bổ mềm hai hướng kề

Đặt $s=8\theta/(2\pi)$, $k=\lfloor s\rfloor$ và $\alpha=s-k$. Pixel đóng
góp vào hai bin tuần hoàn:

$$
h_k\mathrel{+}=m(1-\alpha),\qquad
h_{(k+1)\bmod8}\mathrel{+}=m\alpha.
$$

Trọng số $m$ khiến chuyển động mạnh đóng góp nhiều hơn nhiễu flow rất nhỏ.
Phân bổ mềm tránh gián đoạn giả ở biên bin: hướng 22,5° được chia đều cho 0°
và 45° thay vì nhảy hoàn toàn sang một phía. Quy tắc tuần hoàn cũng làm 337,5°
được chia đúng giữa 315° và 0°.

Histogram được cộng trên mọi pixel tiền cảnh và mọi cặp hợp lệ. Mỗi trong 12
ô có 8 bin, tạo $12\times8=96$ giá trị thô.

### Chuẩn hóa chung 96 chiều

Gọi $H_{b,k}$ là tổng trọng số tại ô $b$, hướng $k$. Vector hướng là:

$$
\widehat H_{b,k}=\frac{H_{b,k}}
{\max\left(\sum_{b=0}^{11}\sum_{k=0}^{7}H_{b,k},\epsilon\right)}.
$$

Chuẩn hóa **một lần trên toàn bộ 96 bin**, không chuẩn hóa từng ô. Nhờ đó ô
có nhiều chuyển động vẫn chiếm tỷ trọng lớn hơn ô ít chuyển động. Nếu chuẩn
hóa mỗi ô riêng, một ô có vài vector nhiễu cũng có tổng bằng một và mất thông
tin “cử động nằm chủ yếu ở đâu”. Khi tổng khối lượng bằng 0, 96 giá trị được
điền 0 và `histogram_valid=false`.

## Cường độ theo ô 24 chiều

Histogram hướng sau chuẩn hóa chủ yếu giữ tỷ lệ hướng/vị trí, nên B bổ sung
cường độ tuyệt đối tương đối. Với $P_{t,b}$ là pixel tiền cảnh của ô $b$ tại
cặp $t$:

$$
q_b(t)=\frac{1}{|P_{t,b}|}\sum_{p\in P_{t,b}}\|r_t(p)\|.
$$

Nếu ô có ít nhất một pixel tiền cảnh, $q_b(t)$ là quan sát hợp lệ. Với mỗi ô,
lấy trung bình và độ lệch chuẩn tổng thể của chuỗi $q_b(t)$ hợp lệ:

$$
[\mu_b,\sigma_b],\qquad b=0,\ldots,11.
$$

Như vậy có $12\times2=24$ chiều. $\mu_b$ đo mức cử động điển hình tại vị trí
đó; $\sigma_b$ đo mức cử động có ổn định hay thay đổi mạnh theo thời gian.
Một ô không có pixel tiền cảnh là thiếu quan sát, không mặc định là chuyển
động bằng 0.

### Ghi chú đối chiếu về ô rỗng

Đoạn trên mô tả **semantics của code hiện tại**. Công thức nguồn dùng mẫu số
`max(|P|,1)` trong một cặp thuộc tập hợp hợp lệ chung, nên ô rỗng có thể được hiểu
là giá trị 0 hợp lệ thay vì bị loại khỏi mean/std. Vì vậy validity riêng từng ô là
một sai khác triển khai đã biết, không phải sửa đổi đặc tả phần 02.

Nếu chọn khớp nguồn ở phiên bản sau, B sẽ giữ 0 cho ô rỗng trong cặp thuộc `G` nhưng
vẫn lưu support count bằng 0 ngoài vector. Thay đổi này làm đổi 24 chiều cường độ và
đầu vào của D, nên phải tăng phiên bản và trích lại B/D. Xem
[tài liệu đối chiếu](implementation-conformance-notes.md).

## Thứ tự 120 chiều

Vector B được ghép nội bộ theo thứ tự cố định:

1. 96 histogram: duyệt `row=0..5`, trong mỗi hàng duyệt `col=0..1`, trong
   mỗi ô duyệt `direction=0..7`;
2. 24 cường độ: cùng thứ tự ô, mỗi ô lưu `[mean, std]`.

Tên trường có dạng:

```text
row_0_col_0_direction_0 ... row_5_col_1_direction_7
row_0_col_0_magnitude_mean, row_0_col_0_magnitude_std ...
row_5_col_1_magnitude_mean, row_5_col_1_magnitude_std
```

Thứ tự này chỉ là hợp đồng biểu diễn, không mã hóa nhãn hay metadata.

## Quy trình xử lý một video

1. Giải mã toàn bộ frame xám theo đúng thứ tự, xác nhận 25 FPS.
2. Tạo $M_t$, $\Omega_t$ và cờ hợp lệ từ pixel bằng pipeline vùng người dùng
   chung với A.
3. Với từng cặp liên tiếp, tính Farneback flow $f_t$.
4. Tính $g_t$ từ pixel mặt nạ trong dải 25–65% chiều cao hộp.
5. Nếu không đủ mặt nạ, hộp hoặc tối thiểu 12 pixel thân, đánh dấu cặp không
   hợp lệ; không tạo quan sát giả.
6. Tính $r_t(p)$ cho pixel tiền cảnh, gán pixel vào lưới 6 × 2.
7. Cộng histogram mềm và tính $q_b(t)$ cho từng ô có quan sát.
8. Chuẩn hóa chung 96 histogram, tính 24 thống kê và xuất metadata chất lượng.

Farneback dùng cấu hình chung `pyr_scale=0.5`, `levels=3`, `winsize=15`,
`iterations=3`, `poly_n=5`, `poly_sigma=1.2`. Cấu hình không thay đổi theo
tên file, nhãn hoặc người.

## Metadata chất lượng ngoài vector

Kết quả B lưu riêng:

- số frame/cặp và số frame có vùng người;
- số, tỷ lệ cặp flow hợp lệ;
- khối lượng histogram trước chuẩn hóa và cờ histogram hợp lệ;
- số/tỷ lệ quan sát của từng ô;
- cờ thống kê cường độ hợp lệ của từng ô.

Metadata này phân biệt “ô có flow hợp lệ bằng 0” với “ô không có pixel để
đo”. Nó phục vụ kiểm soát chất lượng, không thuộc 120 chiều và không tự động
trở thành tín hiệu xếp hạng.

## Ranh giới nội dung và metadata

`extract_feature_b()` chỉ nhận `GrayVideo`; vùng người và flow chỉ nhận mảng
pixel. Đường dẫn chỉ được dùng ở lớp ngoài để mở file và ghi log. Kích thước
và số frame lấy từ chuỗi đã giải mã. FPS container chỉ xác nhận giả thiết lấy
mẫu, không được đưa vào vector.

Tên thư mục hành động và mã người chỉ được đọc sau trích xuất trong script
đánh giá để tính metric hoặc loại ứng viên cùng người. Test tích hợp sao chép
cùng video sang một tên hoàn toàn khác và xác nhận vector B cùng metadata chất
lượng không đổi.

## Ánh xạ sang mã nguồn

| Khối | Vị trí triển khai |
| --- | --- |
| Farneback và $g_t$ dùng chung | `preprocessing/motion_flow.py` |
| $M_t$, $\Omega_t$ | `preprocessing/person_region.py` |
| Gán lưới, histogram mềm và vector B | `features/feature_b.py` |
| Công thức tổng hợp thuần | `summarize_feature_b()` |
| CLI, log và hình lưới/flow | `scripts/extract_feature_b.py` |
| Đánh giá retrieval | `scripts/evaluate_feature_b.py` |

## Công việc đã thực hiện

1. Tách phép Farneback, vùng giữa thân và flow nền dùng chung sang
   `motion_flow.py`; vector A mẫu được kiểm tra không thay đổi.
2. Triển khai vector B 120 chiều, tên trường và quality metadata.
3. Vector hóa phép cộng histogram 12 ô để giảm thời gian xử lý mà không đổi
   công thức.
4. Thêm CLI JSONL/log/hình minh họa và script đánh giá độc lập.
5. Thêm unit test histogram mềm, chuẩn hóa chung, thống kê ô, dữ liệu thiếu,
   clip KTH thật và bất biến khi đổi tên video.

## Đầu vào, đầu ra và log mẫu

Đầu vào:

```text
data/raw/handwaving/person01_handwaving_d1.mp4
140 frame, 139 cặp, 160 × 120, 25 FPS
```

Lệnh:

```powershell
$env:PYTHONPATH = "src"
python scripts/extract_feature_b.py `
  data/raw/handwaving/person01_handwaving_d1.mp4 `
  --output outputs/extracted-features/feature-b/handwaving-sample.jsonl `
  --log-file outputs/intermediate-results/feature-b/handwaving-sample.log `
  --visualization-dir outputs/intermediate-results/feature-b/visualizations
```

Log mẫu:

```text
ok ...person01_handwaving_d1.mp4 frames=140 valid_motion=139/139
histogram_mass=2693.281223 elapsed=1.508s
done completed=1 failed=0 elapsed=1.598s mean=1.598s/video
```

16 giá trị histogram đầu tiên:

```text
[0.036172, 0.029088, 0.043630, 0.034332,
 0.034296, 0.023643, 0.032405, 0.031203,
 0.032596, 0.027894, 0.032370, 0.027181,
 0.033584, 0.024319, 0.021556, 0.020419]
```

Tổng 96 histogram sau chuẩn hóa xấp xỉ 1. Cả 139/139 cặp và 12/12 ô của clip
mẫu có quan sát hợp lệ.

Chạy toàn dataset:

```powershell
python scripts/extract_feature_b.py data/raw `
  --output outputs/extracted-features/feature-b/all-videos.jsonl `
  --log-file outputs/intermediate-results/feature-b/extraction-all.log `
  --workers 4
```

## Hình minh họa

Mặt nạ hiển thị màu xanh, hộp xanh lam, lưới 6 × 2 màu vàng và flow tương đối
trung bình từng ô bằng mũi tên đỏ:

- boxing (artifact cục bộ: `outputs/intermediate-results/feature-b/visualizations/boxing/person01_boxing_d1.png`)
- handclapping (artifact cục bộ: `outputs/intermediate-results/feature-b/visualizations/handclapping/person01_handclapping_d1.png`)
- handwaving (artifact cục bộ: `outputs/intermediate-results/feature-b/visualizations/handwaving/person01_handwaving_d1.png`)
- jogging (artifact cục bộ: `outputs/intermediate-results/feature-b/visualizations/jogging/person01_jogging_d1.png`)
- running (artifact cục bộ: `outputs/intermediate-results/feature-b/visualizations/running/person01_running_d1.png`)
- walking (artifact cục bộ: `outputs/intermediate-results/feature-b/visualizations/walking/person01_walking_d1.png`)

Ca độ phủ thấp nhất chỉ có 7/174 cặp flow hợp lệ; xem
hình low-coverage (artifact cục bộ: `outputs/intermediate-results/feature-b/visualizations/low-coverage/handwaving/person22_handwaving_d2.png`).
Hộp và lưới chỉ xuất hiện ở frame đầu trong tám frame mẫu, phù hợp với cờ
`valid=0` trên các frame còn lại.

## Unit test

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

Sau khi thêm B, bộ hiện tại có 14 test đạt. Năm test B kiểm tra phân bổ mềm
giữa hai hướng, tuần hoàn 315°–0°, chuẩn hóa chung 96 chiều, mean/std theo ô,
điền thiếu có cờ, clip KTH thật và tính bất biến khi file được đổi tên.

## Giới hạn lý thuyết và thực tế

- Histogram gộp toàn video nên không giữ thứ tự các pha chuyển động; D sẽ bổ
  sung cấu trúc thời gian.
- Lưới là hình học theo hộp, không nhận dạng tay/chân thật.
- Hộp hoặc mặt nạ sai làm pixel rơi nhầm hàng/cột và ảnh hưởng cả hướng lẫn
  cường độ.
- $g_t$ sai sẽ cộng một độ lệch chung vào mọi $r_t(p)$.
- Ô ít pixel có thống kê cường độ kém ổn định; quality metadata phải được xem
  cùng vector.
- Flow 2D chịu ảnh hưởng texture, che khuất và aperture problem; B không đo
  chuyển động 3D hay vận tốc vật lý.

Kết quả định lượng toàn dataset và retrieval nằm trong
[báo cáo đánh giá B](../06-evaluation/feature-b-evaluation.md): 599/599 video
hoàn thành và Precision@5 cross-person đạt 80,23%, so với ngẫu nhiên 16,67%.
