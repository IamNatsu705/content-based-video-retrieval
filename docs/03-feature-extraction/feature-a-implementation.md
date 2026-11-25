# Báo cáo triển khai đặc trưng A

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Phạm vi

Đặc trưng A mô tả dịch chuyển toàn vùng người bằng 16 giá trị. Triển khai này
chỉ tạo vector A và metadata chất lượng riêng; chưa ghép A với B–F và chưa ghi
vào PostgreSQL/pgvector. Công thức nguồn trong mục 02 không bị sửa đổi.

Mọi phép đo dùng pixel và diễn biến của chính video. Tên file, thư mục hành
động, mã người và nhãn không được đọc trong quá trình tách vùng, tính optical
flow hoặc tạo vector A. Những thông tin đó chỉ xuất hiện trong script đánh giá
độc lập.

## Mục tiêu lý thuyết

Nhóm A trả lời câu hỏi: **toàn bộ vùng người đang dịch chuyển theo hướng nào,
mạnh đến đâu và ổn định đến mức nào trong suốt video?** Đây là thông tin ở
mức toàn cục, khác với chuyển động cục bộ của tay/chân sẽ được mô tả chi tiết
hơn ở B–D.

Trực giác chính là hai video có thể cùng chứa nhiều pixel chuyển động nhưng
không có cùng kiểu vận động. Một người đi ngang ảnh tạo dịch chuyển thân có
hướng ổn định; một người đứng tại chỗ đưa tay có nhiều chuyển động cục bộ
nhưng tâm thân gần như không rời vị trí. A giữ khác biệt đó bằng flow vùng
giữa cơ thể, dịch chuyển tâm hộp, mức nhất quán hướng và biến thiên theo thời
gian. Ví dụ về các lớp chỉ dùng để diễn giải ý nghĩa; tên lớp không tham gia
tính đặc trưng.

A không cố nhận dạng hành động bằng một luật cứng. Nó chỉ biến chuỗi chuyển
động toàn thân có độ dài thay đổi thành 16 số có thứ tự cố định để sau này có
thể đo khoảng cách giữa hai video.

## Ký hiệu và giả thiết

Video sau giải mã là chuỗi $T\ge2$ frame ảnh xám
$I_0,I_1,\ldots,I_{T-1}$, với $N=T-1$ cặp liên tiếp. Tại frame $t$:

- $M_t$ là mặt nạ nhị phân của vùng người;
- $\Omega_t=(x_t,y_t,w_t,h_t)$ là hộp bao mặt nạ;
- $f_t(p)=(u_t(p),v_t(p))$ là optical flow từ $I_t$ sang $I_{t+1}$;
- $g_t$ là trung vị flow ở vùng giữa người;
- $c_t$ là trung vị flow của nền;
- $H_t=\max(h_t,12)$ là chiều cao chuẩn hóa.

Hệ tọa độ theo ảnh: $x$ tăng sang phải và $y$ tăng xuống dưới. Flow đo bằng
pixel/frame, không phải vận tốc vật lý. Quy ước 25 FPS được kiểm tra để một
bước thời gian có cùng ý nghĩa giữa các clip.

Vector dịch chuyển toàn thân tương đối là:

$$
a_t=\frac{g_t-c_t}{H_t}.
$$

Ba thành phần của công thức có chủ đích khác nhau:

1. $g_t$ lấy chuyển động đại diện của thân thay vì tổng mọi chuyển động tay,
   chân hoặc nhiễu ở biên người.
2. Trừ $c_t$ loại phần chuyển động chung của toàn ảnh do rung, sai số flow
   hoặc dịch chuyển nền. Với camera tĩnh lý tưởng, $c_t$ gần 0.
3. Chia cho $H_t$ đưa kết quả về tỷ lệ chiều cao người/frame, giúp cùng một
   vận động ít phụ thuộc vào việc người đứng gần hay xa camera. Sàn 12 pixel
   tránh khuếch đại nhiễu khi hộp quá nhỏ.

Trung vị được dùng cho $g_t$ và $c_t$ vì flow thường có ngoại lệ tại biên,
vùng ít texture hoặc artefact nén; trung vị bền vững hơn trung bình trước các
giá trị lớn bất thường.

## Công việc đã thực hiện

1. Hoàn thiện bộ đọc video ảnh xám 25 FPS trong
   `src/cbvr/preprocessing/video_reader.py`.
2. Thêm `src/cbvr/preprocessing/person_region.py` để tạo mặt nạ người, hộp bao
   và cờ hợp lệ từ nội dung video.
3. Thêm `src/cbvr/features/feature_a.py` để tính Farneback optical flow,
   $g_t$, $c_t$, $a_t=(g_t-c_t)/\max(h_t,12)$ và 16 thống kê A.
4. Thêm CLI `scripts/extract_feature_a.py` cho một file hoặc toàn bộ thư mục,
   xuất JSONL, log và ảnh kiểm tra.
5. Thêm `scripts/evaluate_feature_a.py` để đánh giá retrieval của riêng A.
6. Thêm 9 bài unit/integration test cho bộ đọc, vùng người và công thức A.

## Quy trình tạo mặt nạ và hộp người

Mặt nạ không có sẵn trong metadata nên phải suy ra từ pixel. Pipeline dùng
hai tín hiệu bổ sung nhau: **chuyển động** cho biết vùng nào có khả năng là
người, còn **ngoại hình khác nền** giúp lấy lại các phần thân đang ít chuyển
động. Các bước cụ thể như sau.

### 1. Tạo hạt chuyển động

Tại frame $t$, ảnh sai khác được lấy với frame liền trước và liền sau:

$$
D_t(p)=\max\left(|I_t(p)-I_{t-1}(p)|,
                  |I_t(p)-I_{t+1}(p)|\right),
$$

với frame đầu/cuối chỉ dùng phía tồn tại. Gaussian blur 5 × 5 giảm nhiễu nén
đơn pixel. Ngưỡng Otsu tự thích nghi phân bố sai khác của từng frame; sàn 6
mức xám ngăn nhiễu rất nhỏ bị coi là chuyển động. Mở hình thái học 3 × 3 bỏ
đốm rời, sau đó giãn một lần để nối các biên chuyển động gần nhau.

Kết quả chỉ là **hạt** chứ chưa phải toàn bộ người: phần thân đứng yên có thể
không xuất hiện trong ảnh sai khác.

### 2. Tạo ứng viên ngoại hình

Với mỗi hàng $y$, nền cục bộ được ước lượng bằng trung vị theo chiều ngang:

$$
b_t(y)=\operatorname{median}_x I_t(x,y),\qquad
E_t(x,y)=|I_t(x,y)-b_t(y)|.
$$

Người chỉ chiếm một phần nhỏ chiều rộng frame KTH nên trung vị hàng thường
đại diện cho nền ở cao độ đó. Cách ước lượng theo hàng phù hợp hơn một mức xám
toàn ảnh vì nền sân/cỏ có thể sáng tối khác nhau theo chiều dọc. $E_t$ được
Gaussian blur 3 × 3, ngưỡng Otsu với sàn 8 và đóng hình thái học để tạo các
thành phần ngoại hình khác nền.

Đây là giả thiết phù hợp với KTH camera tĩnh, một người và nền tương đối đơn
giản; nó không phải bộ phân đoạn người tổng quát cho video tự nhiên.

### 3. Ghép hạt chuyển động với ngoại hình

Chỉ thành phần ngoại hình giao với lân cận của hạt chuyển động được giữ lại.
Điều kiện này có hai tác dụng:

- không chọn một vật nền tối nhưng hoàn toàn đứng yên;
- mở rộng hạt ở tay/chân đang chuyển động sang thân người liền kề nhưng ít
  thay đổi giữa hai frame.

Sau phép đóng 7 × 7, hệ thống chọn thành phần liên thông có giao lớn nhất với
hạt. Hộp bao được lấy từ thành phần này. Hộp cao dưới 20 pixel bị loại vì flow
và phép chia theo chiều cao không còn đáng tin; hộp có $w/h>1{,}5$ bị loại để
tránh mảng chuyển động ngang của nền. Lọc trung vị năm frame giảm rung hộp do
mặt nạ thay đổi nhẹ, nhưng không nội suy frame đã bị đánh dấu không hợp lệ.

Frame bị loại giữ `valid=false`. Không thấy người hoặc không đo được người
không đồng nghĩa người đứng yên, vì vậy không được tự chuyển thành quan sát
chuyển động bằng 0.

## Quy trình ước lượng dịch chuyển

### 1. Optical flow dày

Farneback ước lượng $f_t(p)$ cho mọi pixel từ $I_t$ sang $I_{t+1}$. Thuật
toán xấp xỉ lân cận ảnh bằng đa thức bậc hai và tìm phép dịch chuyển làm hai
xấp xỉ phù hợp. Pyramid nhiều mức cho phép theo dõi dịch chuyển lớn hơn một
pixel trong khi cửa sổ cục bộ giữ được chuyển động nhỏ.

Tham số hiện dùng là `pyr_scale=0.5`, `levels=3`, `winsize=15`,
`iterations=3`, `poly_n=5`, `poly_sigma=1.2`. Đây là cấu hình cố định cho mọi
video, không thay đổi theo nhãn hoặc tên file.

### 2. Flow đại diện của thân $g_t$

Trong hộp $\Omega_t$, hệ thống lấy pixel vừa thuộc $M_t$ vừa nằm từ 25% đến
65% chiều cao hộp. Dải này ưu tiên vùng thân giữa: ổn định hơn tay/chân, nhưng
vẫn dịch chuyển theo toàn bộ cơ thể. Nếu dùng toàn mặt nạ, tay hoặc chân vung
mạnh có thể làm A giống đặc trưng cử động cục bộ thay vì tịnh tiến thân.

$g_t$ là trung vị hai thành phần flow của các pixel trên. Cần ít nhất 12
pixel để phép đo được coi là hợp lệ.

### 3. Flow nền $c_t$

Mặt nạ người được giãn bằng kernel 9 × 9 rồi lấy phần bù làm nền. Việc giãn
tránh lấy nhầm flow ở biên người—nơi flow thường trộn tiền cảnh và nền—vào
ước lượng nền. $c_t$ là trung vị flow của phần nền còn lại.

Khi cả $g_t$, $c_t$ và hộp đều đủ dữ liệu, $a_t$ được tính theo công thức ở
trên và cặp $t$ được đưa vào tập hợp hợp lệ $G$.

## Ghi chú đối chiếu về tâm dịch chuyển

Hai chiều 10–11 của **code hiện tại** dùng tâm hình học của bbox và tập cặp $C$ có
hộp hợp lệ ở cả hai frame. Đặc tả nguồn mô tả tâm vùng tham chiếu chuyển động và
điều kiện gắn với tập hợp hợp lệ của phép đo. Đây là sai khác triển khai đã biết,
không phải một định nghĩa mới thay thế phần 02.

Sai khác thường nhỏ khi hộp đầy đủ và ổn định, nhưng có thể đáng kể khi người ở mép
ảnh hoặc mask/hộp bị cắt. Nếu chuyển sang tâm vùng tham chiếu, phải đổi tên hai
trường `bbox_center_*`, tăng phiên bản và trích lại A. Xem phân tích và kế hoạch tại
[tài liệu đối chiếu triển khai](implementation-conformance-notes.md).

## Từ chuỗi chuyển động đến 16 chiều

Gọi $G$ là tập chỉ số có $a_t$ hợp lệ và đặt $m_t=\|a_t\|$. Gọi
$C$ là tập cặp có hộp hợp lệ ở cả $t$ và $t+1$. Mọi thống kê bên dưới dùng
độ lệch chuẩn tổng thể (`ddof=0`), vì các quan sát hợp lệ đang mô tả toàn bộ
clip chứ không phải mẫu ngẫu nhiên dùng để suy luận một tổng thể khác.

### Chiều 1–4: hướng trung bình và độ phân tán

$$
[\mu_x,\mu_y]=\frac{1}{|G|}\sum_{t\in G}a_t,
$$

$$
[\sigma_x,\sigma_y]
=\sqrt{\frac{1}{|G|}\sum_{t\in G}(a_t-[\mu_x,\mu_y])^2}.
$$

Hai trung bình có dấu giữ hướng dịch chuyển tổng quát. Hai độ lệch chuẩn cho
biết flow thân có ổn định hay liên tục đổi hướng/cường độ. Chỉ lấy độ lớn sẽ
làm mất khác biệt giữa đi sang trái và đi sang phải.

### Chiều 5–9: phân bố mức chuyển động

Ba phân vị $Q_{0.25}(m)$, $Q_{0.50}(m)$, $Q_{0.75}(m)$ mô tả phần thấp,
điển hình và cao của phân bố độ lớn mà ít nhạy với một vài flow ngoại lệ hơn
min/max. Phân vị dùng nội suy tuyến tính tại vị trí $(n-1)p$.

Chiều 8 là cường độ có điều kiện trên quan sát hợp lệ:

$$
\bar m_G=\frac{1}{|G|}\sum_{t\in G}m_t.
$$

Chiều 9 giữ quy ước trung bình trên toàn bộ trục thời gian gốc:

$$
\bar m_N=\frac{1}{N}\sum_{t\in G}m_t.
$$

$\bar m_G$ trả lời “khi đo được thì chuyển động mạnh bao nhiêu”, còn
$\bar m_N$ trả lời “trên toàn clip có bao nhiêu mức chuyển động đã quan sát
được”. Hai số chỉ được diễn giải cùng `motion_pair_ratio`; độ phủ thấp không
được kết luận là ít chuyển động.

### Chiều 10–11: dịch chuyển tâm hộp

Với $o_t$ là tâm hộp, dịch chuyển chuẩn hóa là:

$$
d_t=\frac{o_{t+1}-o_t}{H_t},\qquad t\in C.
$$

Hai chiều lưu $\sum_{t\in C}d_t/N$. Tâm hộp là phép đo hình học độc lập tương
đối với trung vị optical flow. Nó hỗ trợ nhận biết người thực sự đi qua ảnh,
nhưng có thể nhiễu nếu mặt nạ làm hộp co giãn hoặc lệch tâm.

### Chiều 12: tính nhất quán hướng

$$
\kappa=\frac{\left\|\sum_{t\in G}a_t\right\|}
              {\max\left(\sum_{t\in G}\|a_t\|,\epsilon\right)}.
$$

$\kappa$ gần 1 khi các vector phần lớn cùng hướng; gần 0 khi chúng triệt tiêu
do đổi hướng hoặc dao động quanh một vị trí. Đây là tỷ số không thứ nguyên,
không phụ thuộc trực tiếp vào số frame hợp lệ.

### Chiều 13–14: biến đổi giữa hai cặp liền kề

Chỉ khi cả $t-1$ và $t$ hợp lệ và thật sự liền nhau trên trục thời gian, đặt:

$$
\Delta_t=\|a_t-a_{t-1}\|.
$$

Hai chiều lưu trung bình và độ lệch chuẩn của $\Delta_t$. Chúng mô tả độ êm
hay giật/đổi hướng của chuyển động toàn thân. Không nối hai quan sát cách nhau
qua một đoạn không hợp lệ, vì làm vậy sẽ tạo một “bước thời gian” giả.

### Chiều 15–16: tỷ lệ hình học hộp

Với mỗi cặp flow hợp lệ, đặt $r_t=w_t/h_t$. Hai chiều cuối là trung bình và
độ lệch chuẩn của $r_t$. Tỷ lệ này bổ sung thông tin hình học thô về độ mở
của vùng người và độ ổn định hộp; nó không phải nhận dạng tư thế hay bộ phận
cơ thể, và đặc biệt nhạy với chất lượng mặt nạ.

Thứ tự đầu ra hoàn chỉnh:

| Vị trí | Tên đầu ra | Ý nghĩa ngắn |
| ---: | --- | --- |
| 1–2 | `body_motion_mean_x/y` | Hướng dịch chuyển trung bình |
| 3–4 | `body_motion_std_x/y` | Độ phân tán theo hai trục |
| 5–7 | `body_motion_magnitude_q25/q50/q75` | Phân bố mức chuyển động |
| 8 | `body_motion_magnitude_mean_valid` | Cường độ trên cặp hợp lệ |
| 9 | `body_motion_magnitude_mean_all_pairs` | Cường độ chia toàn bộ $N$ cặp |
| 10–11 | `bbox_center_displacement_mean_x/y_all_pairs` | Dịch chuyển tâm hộp chia $N$ |
| 12 | `direction_consistency` | Mức cùng hướng của chuỗi $a_t$ |
| 13–14 | `adjacent_vector_change_mean/std` | Biến đổi giữa cặp liền kề |
| 15–16 | `bbox_aspect_ratio_mean/std` | Hình học và độ ổn định hộp |

Độ lệch chuẩn dùng mẫu số $n$ (`ddof=0`), phân vị dùng nội suy tuyến tính.
Giá trị thiếu được điền 0 trong vector nhưng luôn đi kèm cờ và tỷ lệ chất
lượng ngoài vector.

## Vì sao cần metadata chất lượng riêng

Số 0 có thể có hai nghĩa hoàn toàn khác: phép đo hợp lệ cho thấy không chuyển
động, hoặc phép đo không tồn tại vì không tìm được người/flow. Nếu chỉ lưu
vector, hai trường hợp sẽ không phân biệt được. Vì vậy kết quả A đi kèm:

- số và tỷ lệ frame có vùng người;
- số và tỷ lệ cặp có $a_t$;
- số và tỷ lệ cặp có dịch chuyển tâm;
- số biến đổi liền kề hợp lệ;
- cờ hợp lệ cho thống kê chuyển động, tâm, biến đổi và tỷ lệ hộp.

Các trường này phục vụ kiểm soát chất lượng và phân tích; chúng không nằm
trong 16 chiều và không tự động được dùng làm tín hiệu nội dung khi xếp hạng.

## Ranh giới giữa nội dung và metadata

Đường dẫn chỉ được dùng để mở file và ghi lại video nào sinh ra kết quả nào.
FPS container chỉ được kiểm tra bằng 25 để bảo đảm cùng bước thời gian; nó
không được chèn vào vector. Kích thước frame, số frame, mask, hộp và flow đều
được suy ra khi giải mã chuỗi hình ảnh.

Tên thư mục hành động và mã người chỉ được đọc trong
`scripts/evaluate_feature_a.py` **sau khi vector đã tồn tại**, nhằm tính metric
và tạo giao thức loại cùng người. Chúng không đi ngược vào pipeline trích xuất
và không thay đổi bất kỳ chiều A nào.

## Ánh xạ lý thuyết sang mã nguồn

| Khối lý thuyết | Vị trí triển khai |
| --- | --- |
| Giải mã $I_t$ và duyệt cặp liên tiếp | `preprocessing/video_reader.py` |
| Hạt chuyển động và ứng viên ngoại hình | `preprocessing/person_region.py` |
| $M_t$, $\Omega_t$ và cờ vùng người | `estimate_person_regions()` |
| $f_t$, $g_t$, $c_t$, $a_t$ | `extract_feature_a()` |
| Công thức 16 chiều và metadata chất lượng | `summarize_feature_a()` |
| JSONL, log và ảnh minh họa | `scripts/extract_feature_a.py` |
| Chuẩn hóa và đánh giá retrieval | `scripts/evaluate_feature_a.py` |

## Đầu vào, đầu ra và lệnh chạy

Đầu vào một video mẫu:

```text
data/raw/boxing/person01_boxing_d1.mp4
115 frame, 114 cặp, 160 × 120, 25 FPS
```

Lệnh chạy một video:

```powershell
$env:PYTHONPATH = "src"
python scripts/extract_feature_a.py `
  data/raw/boxing/person01_boxing_d1.mp4 `
  --output outputs/extracted-features/feature-a/boxing-sample.jsonl `
  --log-file outputs/intermediate-results/feature-a/boxing-sample.log `
  --visualization-dir outputs/intermediate-results/feature-a/visualizations
```

Log thực tế:

```text
ok ...person01_boxing_d1.mp4 frames=115 valid_motion=114/114 elapsed=0.699s
done completed=1 failed=0 elapsed=0.727s mean=0.727s/video
```

Vector A đầu ra của clip mẫu:

```text
[-0.000273, 0.000242, 0.001812, 0.003005,
  0.001847, 0.002784, 0.004192, 0.003100,
  0.003100, -0.000241, 0.000368, 0.117621,
  0.003071, 0.001876, 0.385109, 0.022198]
```

Metadata chất lượng tương ứng là 115/115 frame vùng người hợp lệ, 114/114
cặp flow hợp lệ và 113 biến đổi liền kề hợp lệ.

Chạy toàn bộ dataset:

```powershell
python scripts/extract_feature_a.py data/raw `
  --output outputs/extracted-features/feature-a/all-videos.jsonl `
  --log-file outputs/intermediate-results/feature-a/extraction-all.log
```

## Hình kiểm tra

Ảnh liên hệ hiển thị mặt nạ xanh, hộp xanh lam và vector dịch chuyển đỏ:

- boxing (artifact cục bộ: `outputs/intermediate-results/feature-a/visualizations/boxing/person01_boxing_d1.png`)
- handclapping (artifact cục bộ: `outputs/intermediate-results/feature-a/visualizations/handclapping/person01_handclapping_d1.png`)
- handwaving (artifact cục bộ: `outputs/intermediate-results/feature-a/visualizations/handwaving/person01_handwaving_d1.png`)
- jogging (artifact cục bộ: `outputs/intermediate-results/feature-a/visualizations/jogging/person01_jogging_d1.png`)
- running (artifact cục bộ: `outputs/intermediate-results/feature-a/visualizations/running/person01_running_d1.png`)
- walking (artifact cục bộ: `outputs/intermediate-results/feature-a/visualizations/walking/person01_walking_d1.png`)
- trường hợp độ phủ thấp (artifact cục bộ: `outputs/intermediate-results/feature-a/visualizations-low-coverage/handwaving/person22_handwaving_d2.png`)

Các ảnh và JSONL là kết quả sinh cục bộ trong `outputs/`, không được Git theo
dõi. Chúng có thể được tái tạo bằng CLI ở trên.

## Unit test

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

Kết quả hiện tại: 9/9 test đạt. Các test bao phủ đọc ảnh xám và FPS, cảnh
tĩnh, người tổng hợp di chuyển, loại chuyển động ngang không có dáng người,
thống kê đủ 16 chiều, quy tắc chỉ dùng cặp hợp lệ liền kề, điền 0 có cờ chất
lượng và một clip KTH thật.

## Giới hạn đã quan sát

Mặt nạ dựa trên chuyển động và độ tương phản với nền, nên người mặc màu gần
nền có thể chỉ được phát hiện ở một phần nhỏ số frame. Clip thấp nhất hiện có
7/174 cặp flow hợp lệ. Cờ chất lượng giữ trường hợp này khỏi bị diễn giải như
“đứng yên”, nhưng chưa giải quyết được sai số tách vùng. Kết quả định lượng và
phân tích retrieval nằm trong báo cáo đánh giá A.
