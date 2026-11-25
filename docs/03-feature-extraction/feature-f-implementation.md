# Báo cáo triển khai đặc trưng F

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Phạm vi

Đặc trưng F mô tả **tỷ lệ pixel thay đổi trong vùng mở rộng quanh người** bằng 32
giá trị. F được giữ thành vector riêng, chưa ghép A–E và chưa ghi vào
PostgreSQL/pgvector. Đặc tả nguồn trong docs 02 không bị sửa.

Mọi giá trị F bắt nguồn từ hai frame ảnh xám liên tiếp và hộp người được suy ra từ
chính video. Tên file, thư mục, nhãn hành động, mã người và metadata có sẵn không
tham gia xác định miền, ngưỡng, dữ liệu thiếu hoặc vector.

## Câu hỏi mà F trả lời

B và C đo flow chủ yếu trên vùng/mặt nạ người. Tay có thể vươn ra ngoài hộp hoặc bị
mặt nạ bỏ sót. F bổ sung câu hỏi:

> Trong 16 vùng quanh người, bao nhiêu phần pixel ảnh thay đổi đáng kể giữa hai
> frame liên tiếp, và mức thay đổi đó ổn định hay dao động theo thời gian?

F không ước lượng hướng chuyển động và không khẳng định pixel đổi là bộ phận cơ thể.
Nền chuyển động, bóng, thay đổi sáng, rung camera hoặc nhiễu cũng có thể làm tỷ lệ
tăng.

## Miền hình học mở rộng

Tại cặp $(I_t,I_{t+1})$, F dùng hộp người của frame $t$:

$$
B_t=(x_t,y_t,w_t,h_t),
\qquad c_{x,t}=x_t+\frac{w_t}{2}.
$$

Chiều rộng vùng F là:

$$
W_t^F=\max(1.5h_t,\;w_t+0.2h_t).
$$

Biên liên tục trước khi cắt ảnh:

$$
L_t=c_{x,t}-\frac{W_t^F}{2},\quad
R_t=c_{x,t}+\frac{W_t^F}{2},
$$

$$
T_t=y_t-0.15h_t,\quad
D_t=y_t+1.10h_t.
$$

Vùng rộng tối thiểu 1,5 lần chiều cao để có không gian hai bên cho tay; phần trên
thêm 15% chiều cao và phần dưới thêm 10% để giảm mất chuyển động sát mép hộp.

F dùng hộp ở $t$, không yêu cầu hộp ở $t+1$: phép đo so sánh cùng tọa độ ảnh, còn
miền tham chiếu được cố định bởi trạng thái đầu cặp. Cách này tránh làm vùng đo thay
đổi giữa hai ảnh chỉ vì hộp ở frame sau dao động.

## Chia 4 × 4 trước khi cắt biên ảnh

Các cạnh lưới liên tục được tạo từ toàn miền hình học:

$$
x_c=L_t+c\frac{R_t-L_t}{4},\quad c=0,\ldots,4,
$$

$$
y_r=T_t+r\frac{D_t-T_t}{4},\quad r=0,\ldots,4.
$$

Ô $(r,c)$ là $[x_c,x_{c+1})\times[y_r,y_{r+1})$. Chỉ sau khi tạo đủ 16 ô mới lấy
giao từng ô với ảnh. Vì vậy khi người sát mép, ô ngoài ảnh có thể thiếu hoặc rỗng
nhưng các ô còn lại không bị kéo giãn để lấp chỗ. Vị trí “trái ngoài”, “trái trong”,
“phải trong”, “phải ngoài” vẫn có cùng ý nghĩa hình học.

Để ánh xạ biên thực sang lưới pixel một cách xác định, triển khai nhận pixel $(x,y)$
khi tâm $(x+0.5,y+0.5)$ nằm trong ô liên tục. Một khoảng $[a,b)$ vì vậy trở thành:

$$
[\lceil a-0.5\rceil,\;\lceil b-0.5\rceil)
$$

rồi mới chặn vào biên ảnh. Quy ước tâm pixel tránh chồng lặp và khe hở giữa hai ô
kề nhau.

## Phép đo thay đổi ảnh

Tại cùng tọa độ ảnh $p$, tính:

$$
\Delta_t(p)=|I_{t+1}(p)-I_t(p)|.
$$

Một pixel được xem là thay đổi khi:

$$
\Delta_t(p)>12.
$$

Dấu lớn hơn là nghiêm ngặt: chênh lệch đúng 12 không được tính. Với phần giao ảnh
$C_{t,r,c}$ của một ô, tỷ lệ là:

$$
q_{t,r,c}=\frac{1}{|C_{t,r,c}|}
\sum_{p\in C_{t,r,c}}
\mathbf{1}[\Delta_t(p)>12].
$$

Mẫu số là số pixel thật trong phần giao, không phải diện tích ô hình học trước khi
clip. Do đó $q$ luôn nằm trong $[0,1]$ ngay cả khi ô chỉ còn một dải nhỏ trong ảnh.

Ngưỡng 12 loại một phần nhiễu mức xám nhỏ nhưng chưa được chứng minh tối ưu. F dùng
hiệu ảnh trực tiếp thay vì optical flow vì mục tiêu là mức thay đổi ngoại vi, kể cả
vùng không có đủ texture để ước lượng flow tin cậy.

## Cặp hợp lệ riêng của F

Cặp $t$ được xem xét khi:

- hộp người tại frame $t$ hợp lệ;
- $h_t\ge16$;
- ô đang xét có phần giao khác rỗng với ảnh.

Mỗi ô có tập cặp hợp lệ riêng $\mathcal V_{r,c}$. Cặp có ít nhất một ô hợp lệ được
đánh dấu `pair_valid`; ô rỗng không được coi là tỷ lệ thay đổi bằng 0.

Bộ tách người dùng chung đã loại các thành phần ngang cực đoan với $w/h>1.5$, nhưng
F **không thêm** điều kiện cũ $h_t\ge1.2w_t$. Điều kiện riêng của F chỉ là chiều cao
tối thiểu 16 pixel và phần giao ảnh của từng ô.

## Mean và standard deviation: 32 chiều

Với từng ô:

$$
\mu_{r,c}=\frac{1}{|\mathcal V_{r,c}|}
\sum_{t\in\mathcal V_{r,c}}q_{t,r,c},
$$

$$
\sigma_{r,c}=\sqrt{
\frac{1}{|\mathcal V_{r,c}|}
\sum_{t\in\mathcal V_{r,c}}(q_{t,r,c}-\mu_{r,c})^2
}.
$$

Mean biểu diễn mức thay đổi điển hình; standard deviation biểu diễn mức dao động của
tỷ lệ theo thời gian. Dùng standard deviation tổng thể (`ddof=0`) vì các cặp hợp lệ
là toàn bộ quan sát của video, không phải mẫu để ước lượng một quần thể khác.

Vector duyệt row-major từ trên xuống dưới, trái sang phải; mỗi ô lưu `[mean, std]`:

```text
cell_0_0_change_ratio_mean
cell_0_0_change_ratio_std
cell_0_1_change_ratio_mean
...
cell_3_3_change_ratio_std
```

16 ô × hai thống kê tạo đúng 32 chiều.

## Dữ liệu thiếu và metadata chất lượng

Ô không có quan sát được điền hai số 0 và có `cell_statistics_valid=false`. Nhờ đó
không nhầm một ô bị cắt hoàn toàn với một ô hợp lệ nhưng không có pixel nào đổi quá
ngưỡng.

F lưu ngoài vector:

- số frame/cặp và số frame có vùng người;
- số/tỷ lệ cặp có hộp đủ điều kiện và cặp F hợp lệ;
- số cặp bị loại do hộp thấp hơn 16 pixel;
- số/tỷ lệ quan sát và cờ hợp lệ riêng cho 16 ô;
- mean và minimum số pixel phần giao của từng ô.

Quality metadata không tự động tham gia khoảng cách retrieval.

## Quy trình xử lý một video

1. Giải mã frame ảnh xám, xác nhận kích thước nhất quán và 25 FPS.
2. Ước lượng mặt nạ/hộp người từ chuỗi pixel.
3. Với mỗi cặp, lấy hộp ở frame đầu và kiểm tra $h_t\ge16$.
4. Tạo miền mở rộng và chia lưới 4 × 4 trong tọa độ hình học.
5. Lấy giao từng ô với ảnh mà không đổi vị trí lưới.
6. Tính `absdiff` tại cùng tọa độ, đếm pixel có chênh lệch lớn hơn 12.
7. Tổng hợp mean/std trên tập cặp hợp lệ riêng của từng ô.
8. Xuất vector, quality metadata, JSONL, log và hình chẩn đoán.

## Ranh giới nội dung và metadata

`extract_feature_f()` chỉ nhận `GrayVideo`. Call graph trích xuất là:

```text
decoded pixels
  -> estimate_person_regions(frames)
  -> feature_f_geometry(box_t)
  -> feature_f_cell_intersections(...)
  -> absdiff(frame_t, frame_t+1)
  -> summarize_feature_f(...)
```

Đường dẫn chỉ mở file và ghi record/log. Nhãn hành động và mã người chỉ được parser
đánh giá đọc sau khi `all.jsonl` đã tồn tại. Test đổi tên sao chép nguyên video sang
tên không liên quan và xác nhận vector/quality không đổi.

## Ánh xạ sang mã nguồn

| Khối | Vị trí triển khai |
| --- | --- |
| Miền mở rộng | `feature_f_geometry()` |
| Chia lưới và giao ảnh | `feature_f_cell_intersections()` |
| Tỷ lệ đổi của một cặp | `measure_frame_pair_change()` |
| Tổng hợp 32 chiều | `summarize_feature_f()` |
| Pipeline video | `extract_feature_f()` |
| CLI/log/hình | `scripts/extract_feature_f.py` |
| Đánh giá retrieval | `scripts/evaluate_feature_f.py` |

## Công việc đã thực hiện

1. Triển khai đủ 32 chiều cùng thứ tự và tên trường ổn định.
2. Tách riêng hình học, giao ảnh, phép đo cặp và phép tổng hợp để test xác định.
3. Giữ cờ/số quan sát riêng từng ô và số pixel thực sau clip.
4. Thêm CLI chạy file/thư mục, JSONL, log và chế độ bốn process.
5. Tạo hình pixel thay đổi, lưới ngoại vi và heatmap mean/std.
6. Thêm test ngưỡng, cắt biên, hộp thấp, dữ liệu thiếu, clip thật và đổi tên.
7. Chạy toàn bộ 599 video và đánh giá F độc lập.

## Đầu vào, đầu ra và log mẫu

Đầu vào đại diện:

```text
data/raw/handwaving/person01_handwaving_d1.mp4
140 frame, 139 cặp, 160 × 120, 25 FPS
```

Lệnh:

```powershell
$env:PYTHONPATH = "src"
python scripts/extract_feature_f.py `
  data/raw/handwaving/person01_handwaving_d1.mp4 `
  --output outputs/extracted-features/feature-f/samples/handwaving.jsonl `
  --log-file outputs/intermediate-results/feature-f/logs/handwaving.log `
  --visualization-dir outputs/intermediate-results/feature-f/visualizations
```

Log mẫu:

```text
ok ...person01_handwaving_d1.mp4 frames=140 valid_f=139/139
cells=16/16 small_height=0 elapsed=0.319s
done completed=1 failed=0 elapsed=0.430s mean=0.430s/video
```

Clip này có mean lớn nhất ở hai ô giữa hàng trên: 0,1037 và 0,1069. Đây là vị trí
cánh tay thường đi qua khi vẫy; nó là diễn giải từ ảnh minh họa, không phải nhãn được
dùng để tạo vector.

## Hình minh họa

Trong mỗi hình:

- mặt nạ người màu xanh và hộp người xanh lam;
- lưới 4 × 4 là miền F sau khi giao ảnh;
- pixel đỏ có $|I_{t+1}-I_t|>12$;
- hai heatmap dưới cùng là mean và standard deviation của 16 ô.

- boxing (artifact cục bộ: `outputs/intermediate-results/feature-f/visualizations/boxing/person01_boxing_d1.png`)
- handclapping (artifact cục bộ: `outputs/intermediate-results/feature-f/visualizations/handclapping/person01_handclapping_d1.png`)
- handwaving (artifact cục bộ: `outputs/intermediate-results/feature-f/visualizations/handwaving/person01_handwaving_d1.png`)
- jogging (artifact cục bộ: `outputs/intermediate-results/feature-f/visualizations/jogging/person01_jogging_d1.png`)
- running (artifact cục bộ: `outputs/intermediate-results/feature-f/visualizations/running/person01_running_d1.png`)
- walking (artifact cục bộ: `outputs/intermediate-results/feature-f/visualizations/walking/person01_walking_d1.png`)
- ca độ phủ thấp 7/174 cặp (artifact cục bộ: `outputs/intermediate-results/feature-f/visualizations/low-coverage/handwaving/person22_handwaving_d2.png`)
- ca miền bị cắt ở mép ảnh (artifact cục bộ: `outputs/intermediate-results/feature-f/visualizations/clipped-edge/walking/person10_walking_d2.png`)

Ca mép ảnh cho thấy các cột ngoài không được kéo vào khung; ở toàn dataset có một ô
từng chỉ còn ba pixel phần giao. Ca độ phủ thấp vẫn cho vector hữu hạn nhưng chỉ dựa
trên bảy cặp nên phải đọc cùng quality metadata.

## Unit và integration test

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

Tám test F kiểm tra công thức miền, chia trước khi clip, ngưỡng nghiêm ngặt, cùng tọa
độ ảnh, hộp thấp hơn 16, tập hợp lệ riêng từng ô, dữ liệu thiếu, clip KTH thật và bất
biến tên file. Sau khi thêm F, toàn bộ 44 test preprocessing/A–F đều đạt.

## Giới hạn

- F đếm mọi thay đổi ảnh, không phân biệt tay với nền, bóng hoặc rung camera.
- Ngưỡng 12 cố định có thể quá nhạy hoặc quá cứng ở điều kiện sáng khác.
- Ô sau clip có rất ít pixel tạo tỷ lệ có phương sai lớn; số pixel được lưu ngoài
  vector để giám sát.
- Hộp sai làm lưới sai; độ phủ cao không chứng minh định vị đúng.
- Mean/std bỏ thứ tự chuyển động và không giữ hướng.
- F dùng hộp frame đầu, nên chuyển động camera/người lớn có thể đưa nội dung mới vào
  vùng dù bộ phận cơ thể không cử động cục bộ.
- Z-score và trọng số khi kết hợp nhóm phải được fit trên tập tham chiếu, không dùng
  nhãn để điều chỉnh.

Kết quả toàn dataset nằm trong
[báo cáo đánh giá F](../06-evaluation/feature-f-evaluation.md): 599/599 video hoàn
thành và Precision@5 cross-person đạt 63,14%, so với ngẫu nhiên 16,67%.
