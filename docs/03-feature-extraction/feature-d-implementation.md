# Báo cáo triển khai đặc trưng D

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Phạm vi

Đặc trưng D mô tả **tính lặp, nhịp và diễn biến đầu–cuối của hoạt động theo
sáu hàng trên vùng người** bằng 84 giá trị. D là vector riêng, chưa ghép với
A–C/E/F và chưa ghi PostgreSQL/pgvector. Đặc tả nguồn trong docs 02 không bị
sửa.

Mọi tín hiệu D bắt nguồn từ frame, mặt nạ, hộp người và relative optical flow
của chính video. Nhãn hành động, tên file/thư mục và mã người không tham gia
tạo chuỗi, chọn đoạn, tính tương quan, điền thiếu hay tạo vector.

## Câu hỏi mà D trả lời

A giữ tịnh tiến toàn thân; B giữ vị trí, hướng và cường độ cử động; C giữ
quan hệ hai phía. D bổ sung hai câu hỏi thời gian:

1. hoạt động ở mỗi độ cao có lặp lại sau một khoảng frame hay không;
2. mức hoạt động thay đổi thế nào giữa đầu, giữa và cuối video?

D không tự khẳng định tần số bước chân hay chu kỳ sinh học. Nó chỉ đo
autocorrelation và mức hoạt động của tín hiệu ảnh 2D sau tiền xử lý.

## Tín hiệu hoạt động dùng chung với B

B chia hộp người thành 6 hàng × 2 cột. Với hàng $b$ tại cặp frame $t$, gọi
$m_{b,L}(t)$ và $m_{b,R}(t)$ là **mức relative-flow trung bình trên pixel
tiền cảnh** của hai ô cường độ trong B. D dùng:

$$
s_b(t)=\frac{m_{b,L}(t)+m_{b,R}(t)}{2}.
$$

Quan sát hàng chỉ hợp lệ khi cả hai ô B và cặp flow đều hợp lệ. Nếu một phía
không có pixel để đo, $s_b(t)$ được điền 0 nhưng `row_valid=false`; số 0 đó
không được hiểu là đứng yên.

Việc tái sử dụng trực tiếp chẩn đoán B bảo đảm D dùng cùng mặt nạ, hộp,
$r_t=(f_t-g_t)/\max(h_t,12)$ và định nghĩa cường độ, thay vì tạo một tín hiệu
khác chỉ có tên tương tự.

## Đoạn hợp lệ liên tục dài nhất

Với từng hàng, D tìm đoạn `True` liên tục dài nhất trong `row_valid[:, b]`.
Nếu có nhiều đoạn bằng nhau, chọn đoạn xuất hiện sớm nhất để kết quả xác định.
Chỉ đoạn này được dùng cho detrend và autocorrelation.

Đây là cách làm của **code hiện tại** và là sai khác đã biết so với cách diễn đạt
một tập `G`/đoạn liên tục chung trong nguồn. Hệ quả là sáu hàng có thể tính lag trên
sáu khoảng thời gian khác nhau; cách này bảo thủ trước ô thiếu nhưng làm coverage D
thấp hơn và không được gọi là khớp tuyệt đối. Nếu chuyển sang `G` chung, phải cập
nhật đồng thời semantics ô rỗng của B, quality mask, unit test và trích lại B/D.
Chi tiết tại
[tài liệu đối chiếu](implementation-conformance-notes.md).

Không được gom mọi quan sát hợp lệ thành một chuỗi mới: làm vậy sẽ nối hai
thời điểm vốn bị ngăn bởi khoảng mất mặt nạ và tạo ra lag giả. Độ dài/start
của đoạn được lưu ngoài vector để kiểm tra độ tin cậy.

## Loại xu hướng tuyến tính

Trên đoạn dài nhất $x_0,\ldots,x_{n-1}$, khớp bình phương tối thiểu:

$$
\hat x_t=at+b,
$$

sau đó dùng chuỗi:

$$
z_t=x_t-\hat x_t.
$$

Detrend ngăn một video tăng/giảm hoạt động dần dần tạo autocorrelation cao ở
nhiều lag dù không có dao động lặp. Nó chỉ loại đường thẳng, không làm phẳng
chu kỳ ngắn.

## 48 hệ số tại các lag cố định

Tám lag được quy định:

```text
3, 5, 8, 12, 16, 24, 32, 48 frame
```

Ở 25 FPS, chúng tương ứng 0,12–1,92 giây. Với mỗi lag $\ell$, D tính Pearson
giữa hai đoạn chồng lấp:

$$
r_b(\ell)=\operatorname{corr}
\left(z_0,\ldots,z_{n-\ell-1};
z_\ell,\ldots,z_{n-1}\right).
$$

Một hệ số chỉ hợp lệ khi:

- $n\ge\max(25,2\ell)$;
- độ lệch chuẩn toàn chuỗi detrend ít nhất $10^{-4}$;
- hai đoạn chồng lấp có mẫu số Pearson khác 0.

Nếu thiếu điều kiện, chiều được điền 0 và có cờ `fixed_lag_valid=false` cùng
số cặp chồng lấp. Một tương quan yếu nhưng tính được vẫn được giữ nguyên; hệ
thống không dùng ngưỡng lớp hoặc xóa tám hệ số chỉ vì không thấy đỉnh mạnh.

Sáu hàng × tám lag tạo 48 chiều đầu.

## 12 chiều đỉnh lặp

Ngoài tám vị trí cố định, D khảo sát mọi lag nguyên:

$$
3\le\ell\le L,\qquad L=\min(48,\lfloor n/2\rfloor).
$$

Trong miền nội bộ $4\le\ell\le L-1$, một lag là đỉnh khi tương quan hợp lệ,
dương và **lớn hơn nghiêm ngặt** hai lag kề. Chọn đỉnh có tương quan lớn nhất;
nếu hòa, chọn lag nhỏ hơn để kết quả ổn định. Mỗi hàng lưu:

$$
\nu_b=\frac{\ell_{peak}}{48},\qquad
\pi_b=r_b(\ell_{peak}).
$$

Nếu không có đỉnh, hai giá trị bằng 0 và `peak_valid=false`. Không có đỉnh
không đồng nghĩa không lặp; chuỗi có thể quá ngắn, thiếu liên tục hoặc không
có cực đại nội bộ đủ điều kiện.

## 24 chiều diễn biến theo bốn đoạn

Toàn bộ $N=T-1$ vị trí thời gian gốc được chia bằng `array_split` thành bốn
đoạn gần bằng nhau. Trong mỗi đoạn và mỗi hàng, lấy mean của các $s_b(t)$ hợp
lệ tại đúng vị trí gốc:

$$
d_{j,b}=\operatorname{mean}
\{s_b(t):t\in\mathcal T_j,\operatorname{valid}_b(t)\}.
$$

Không dồn quan sát hợp lệ trước khi chia. Vì vậy một khoảng mất dữ liệu giữa
video không bị đẩy sang đoạn đầu. Đoạn không có quan sát được điền 0 kèm cờ
và số quan sát riêng. Bốn đoạn × sáu hàng tạo 24 chiều cuối.

## Thứ tự 84 chiều

Vector D có thứ tự cố định:

1. 48 autocorrelation: `row=0..5`, trong mỗi hàng duyệt tám lag theo
   `[3,5,8,12,16,24,32,48]`;
2. 12 đỉnh: mỗi hàng lưu `[peak_lag_normalized, peak_correlation]`;
3. 24 đoạn: `segment=0..3`, trong mỗi đoạn duyệt `row=0..5`.

Tên trường ví dụ:

```text
row_0_lag_3_correlation ... row_5_lag_48_correlation
row_0_peak_lag_normalized, row_0_peak_correlation ...
segment_0_row_0_activity_mean ... segment_3_row_5_activity_mean
```

## Metadata chất lượng ngoài vector

D lưu riêng:

- số frame/cặp và độ phủ vùng/flow;
- số/tỷ lệ quan sát của từng hàng;
- start/length đoạn liên tục dài nhất và độ lệch chuẩn sau detrend;
- cờ hợp lệ và số cặp chồng lấp cho 48 lag cố định;
- cờ đỉnh cùng lag frame gốc;
- số/tỷ lệ quan sát và cờ cho 24 thống kê đoạn.

Nhờ vậy 0 do thiếu dữ liệu được phân biệt với autocorrelation hoặc hoạt động
hợp lệ bằng 0. Quality metadata không thuộc 84 chiều và không tự động tham gia
xếp hạng.

## Quy trình xử lý một video

1. Giải mã frame xám theo đúng thứ tự, xác nhận 25 FPS.
2. Chạy pipeline B để lấy mặt nạ, hộp, relative flow và cường độ 12 ô.
3. Trung bình hai ô mỗi hàng, giữ cờ hợp lệ theo vị trí thời gian gốc.
4. Tìm đoạn liên tục hợp lệ dài nhất riêng cho từng hàng.
5. Detrend tuyến tính và tính tám autocorrelation cố định.
6. Quét mọi lag 3–48 đủ điều kiện để tìm đỉnh dương cục bộ.
7. Chia toàn bộ trục thời gian gốc thành bốn đoạn và tính mean hợp lệ.
8. Xuất vector, quality metadata, log và biểu đồ chẩn đoán.

## Ranh giới nội dung và metadata

`extract_feature_d()` chỉ nhận `GrayVideo`; toàn bộ chuỗi D được lấy từ
`FeatureBDiagnostics` đã suy ra từ pixel. Đường dẫn chỉ mở file và ghi log.
Tên hành động/mã người chỉ được script đánh giá đọc sau khi JSONL hoàn tất.
Test sao chép cùng video sang tên không liên quan và xác nhận vector/quality
không đổi.

## Ánh xạ sang mã nguồn

| Khối | Vị trí triển khai |
| --- | --- |
| Chuỗi cường độ B theo hàng | `row_activity_from_feature_b()` |
| Đoạn liên tục | `longest_contiguous_valid_segment()` |
| Detrend | `linear_detrend()` |
| Pearson theo lag | `lagged_correlation()` |
| Tổng hợp 84 chiều | `summarize_feature_d()` |
| CLI/log/biểu đồ | `scripts/extract_feature_d.py` |
| Đánh giá retrieval | `scripts/evaluate_feature_d.py` |

## Công việc đã thực hiện

1. Triển khai 84 chiều và tên trường ổn định.
2. Dùng trực tiếp chuỗi cường độ B, không tái định nghĩa nguồn tín hiệu.
3. Tách các phép đoạn liên tục, detrend, lag và tổng hợp thành hàm thuần.
4. Thêm metadata cho từng lag/đỉnh/đoạn, CLI song song và JSONL.
5. Tạo timeline giữ khoảng mất dữ liệu và ranh giới bốn đoạn gốc.
6. Thêm test chuỗi nhân tạo, clip KTH thật và bất biến tên file.

## Đầu vào, đầu ra và log mẫu

Đầu vào đại diện:

```text
data/raw/handclapping/person01_handclapping_d1.mp4
118 frame, 117 cặp, 160 × 120, 25 FPS
```

Lệnh:

```powershell
$env:PYTHONPATH = "src"
python scripts/extract_feature_d.py `
  data/raw/handclapping/person01_handclapping_d1.mp4 `
  --output outputs/extracted-features/feature-d/samples/handclapping.jsonl `
  --log-file outputs/intermediate-results/feature-d/logs/handclapping.log `
  --visualization-dir outputs/intermediate-results/feature-d/visualizations
```

Log mẫu:

```text
ok ...person01_handclapping_d1.mp4 frames=118 valid_motion=117/117
fixed_lags=48/48 peaks=6/6 elapsed=1.532s
done completed=1 failed=0 elapsed=1.646s mean=1.646s/video
```

Clip mẫu có đoạn liên tục dài 117 ở cả sáu hàng và đỉnh lag 24 frame ở cả
sáu hàng. Các cặp `[lag/48, correlation]` là:

```text
[[0.500000, 0.810657], [0.500000, 0.613539],
 [0.500000, 0.867935], [0.500000, 0.835223],
 [0.500000, 0.827268], [0.500000, 0.835306]]
```

Đây là đỉnh của tín hiệu ảnh, không được gọi trực tiếp là tần số vỗ tay thật.

## Hình minh họa

Phần trên của hình hiển thị tám frame mẫu với mặt nạ xanh, hộp xanh lam và
sáu hàng vàng. Phần dưới hiển thị sáu chuỗi hoạt động:

- đường xanh là quan sát hợp lệ tại vị trí thời gian gốc;
- vạch đỏ dưới đáy là vị trí thiếu;
- nền bốn màu là bốn đoạn gốc;
- khung trắng là đoạn liên tục dài nhất;
- nhãn bên trái ghi số lag cố định hợp lệ và đỉnh được chọn.

- boxing (artifact cục bộ: `outputs/intermediate-results/feature-d/visualizations/boxing/person01_boxing_d1.png`)
- handclapping (artifact cục bộ: `outputs/intermediate-results/feature-d/visualizations/handclapping/person01_handclapping_d1.png`)
- handwaving (artifact cục bộ: `outputs/intermediate-results/feature-d/visualizations/handwaving/person01_handwaving_d1.png`)
- jogging (artifact cục bộ: `outputs/intermediate-results/feature-d/visualizations/jogging/person01_jogging_d1.png`)
- running (artifact cục bộ: `outputs/intermediate-results/feature-d/visualizations/running/person01_running_d1.png`)
- walking (artifact cục bộ: `outputs/intermediate-results/feature-d/visualizations/walking/person01_walking_d1.png`)

Hai ca lỗi/độ phủ thấp:

- flow chỉ hợp lệ 7/174 cặp (artifact cục bộ: `outputs/intermediate-results/feature-d/visualizations/low-coverage/handwaving/person22_handwaving_d2.png`);
- flow tổng thể hợp lệ nhưng năm hàng thiếu tính liên tục (artifact cục bộ: `outputs/intermediate-results/feature-d/visualizations/short-continuity/boxing/person04_boxing_d3.png`).

## Unit và integration test

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

Chín test D kiểm tra đoạn liên tục/hòa, detrend tuyến tính, điều kiện độ dài,
chu kỳ nhân tạo, nguồn tín hiệu từ hai ô B, tìm đỉnh, chia bốn đoạn không dồn
thời gian, dữ liệu thiếu, clip thật và bất biến khi đổi tên. Sau khi thêm D,
toàn bộ 29 test A–D/preprocessing đều đạt.

## Giới hạn lý thuyết và thực tế

- Đoạn liên tục dài nhất bỏ qua các đoạn hợp lệ ngắn hơn; đây là đánh đổi để
  không nối qua khoảng mất dữ liệu.
- Video ngắn hoặc mặt nạ chập chờn làm nhiều lag dài không đủ điều kiện.
- Đỉnh dương có thể là bội của chu kỳ cơ sở, không nhất thiết lag nhỏ nhất.
- Detrend chỉ loại xu hướng tuyến tính, không loại mọi biến thiên chậm.
- Bốn mean đoạn giữ diễn biến thô nhưng không giữ thứ tự chi tiết trong đoạn.
- Autocorrelation mô tả nhịp tín hiệu ảnh, không chứng minh tần số chuyển động
  vật lý hay bước chân thật.

Kết quả toàn dataset và retrieval nằm trong
[báo cáo đánh giá D](../06-evaluation/feature-d-evaluation.md): 599/599 video
hoàn thành và Precision@5 cross-person đạt 67,18%, so với ngẫu nhiên 16,67%.
