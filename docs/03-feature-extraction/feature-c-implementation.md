# Báo cáo triển khai đặc trưng C

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Phạm vi

Đặc trưng C mô tả **phối hợp chuyển động giữa hai phía trái–phải của vùng
người** bằng 24 giá trị. C được lưu thành vector riêng, chưa ghép với A, B
hoặc D–F và chưa ghi PostgreSQL/pgvector. Đặc tả nguồn trong docs 02 được giữ
nguyên.

Mọi giá trị C được tạo từ frame đã giải mã, mặt nạ, hộp người và optical flow
của chính video. Tên file, tên thư mục hành động, mã người và nhãn không tham
gia tách vùng, tính flow, điền thiếu, chuẩn hóa hay tạo vector.

## Câu hỏi mà C trả lời

A mô tả tịnh tiến toàn thân; B cho biết cử động tương đối nằm ở đâu, theo
hướng nào và mạnh đến đâu. C bổ sung quan hệ đồng thời giữa hai nửa:

> Ở cùng một độ cao tương đối trên cơ thể, hai phía có hoạt động cân bằng và
> biến thiên cùng nhau hay không; thành phần ngang của chúng đang đồng thời
> hướng vào hay ra khỏi trục giữa ảnh?

Ví dụ, hai tay có thể cùng chuyển động vào giữa, cùng mở ra ngoài hoặc chỉ
một phía hoạt động mạnh. Đây chỉ là mô tả hình học theo ảnh. Hệ thống không
nhận dạng tay thật, không xác định tiếp xúc và không dùng nhãn hành động để
suy ra quan hệ.

## Ký hiệu và relative flow dùng chung với B

Với cặp frame liên tiếp $I_t,I_{t+1}$:

- $M_t$ là mặt nạ người, $\Omega_t=(x_t,y_t,w_t,h_t)$ là hộp bao;
- $f_t(p)=(u_t,v_t)$ là optical flow dày;
- $g_t$ là trung vị flow của pixel mặt nạ trong dải 25–65% chiều cao hộp;
- $H_t=\max(h_t,12)$.

C dùng đúng relative flow của B:

$$
r_t(p)=\frac{f_t(p)-g_t}{H_t}.
$$

Trừ $g_t$ loại thành phần dịch chuyển chung của thân để quan hệ trái–phải
không bị hướng đi của cả người chi phối. Chia $H_t$ làm cường độ ít phụ thuộc
kích thước người trong ảnh. Vì A–C dùng cùng phép đo này, khác biệt giữa chúng
nằm ở cách tổng hợp thông tin chứ không phải ở nguồn dữ liệu.

## Mặt nạ hỗ trợ 7 × 7

Mặt nạ $M_t$ có thể bỏ sót biên tay hoặc phần chuyển động mảnh. C tạo mặt nạ
hỗ trợ $S_t$ bằng phép dilation với lân cận vuông 7 × 7, tức mở rộng tối đa
ba pixel về mỗi phía. Sau dilation, mọi pixel ngoài $\Omega_t$ bị loại:

$$
S_t=\operatorname{dilate}_{7\times7}(M_t)\cap\Omega_t.
$$

Giới hạn trong hộp ngăn vùng hỗ trợ lan vào nền xa. Dilation không tạo nhãn
người mới; nó chỉ cho phép phép đo flow lấy thêm lân cận sát mặt nạ. Hình minh
họa dùng xanh lá cho $M_t$ và cam cho phần $S_t\setminus M_t$.

## Lưới sáu hàng và hai nửa

Hộp được chia trong hệ tọa độ tương đối thành 6 hàng và 2 nửa trái–phải. Với
pixel $(x,y)$:

$$
b=\min\left(5,\left\lfloor6\frac{y-y_t}{h_t}\right\rfloor\right),\qquad
s=\min\left(1,\left\lfloor2\frac{x-x_t}{w_t}\right\rfloor\right).
$$

Lưới bám theo hộp người thay vì tọa độ ảnh. Sáu hàng cho phép quan hệ hai phía
được đo riêng ở các độ cao khác nhau; hai nửa dùng trục giữa hình học của hộp.
Các hàng không phải nhãn giải phẫu và trục giữa không bảo đảm trùng trục cơ
thể khi người xoay hoặc hộp bị lệch.

## Mức hoạt động trái–phải

Gọi $C_{b,L}$ và $C_{b,R}$ là toàn bộ pixel hình học của hai nửa ở hàng $b$;
$A_{b,L}$ và $A_{b,R}$ là diện tích đầy đủ của chúng. Mức hoạt động là:

$$
L_b(t)=\frac{\sum_{p\in S_t\cap C_{b,L}}\|r_t(p)\|}{A_{b,L}},\qquad
R_b(t)=\frac{\sum_{p\in S_t\cap C_{b,R}}\|r_t(p)\|}{A_{b,R}}.
$$

Mẫu số là **toàn diện tích nửa ô**, kể cả pixel ngoài mặt nạ hỗ trợ. Cách này
giữ cả mức flow lẫn tỷ lệ vùng người chiếm ô. Nếu chỉ chia cho số pixel hỗ
trợ, một mảng rất nhỏ có flow nhiễu có thể được xem mạnh tương đương một vùng
chuyển động rộng.

## Cân bằng hai phía

Tại mỗi cặp hợp lệ:

$$
q_b(t)=\frac{\min(L_b(t),R_b(t))}
{\max(L_b(t),R_b(t),\epsilon)}.
$$

$q_b$ gần 1 khi hai phía hoạt động ở mức tương tự và gần 0 khi một phía chiếm
ưu thế. Khi cả hai phía bằng 0, tử số bằng 0 nên quy ước $q_b=0$: không có
hoạt động không được gọi là phối hợp cân bằng. Chiều đầu tiên của mỗi hàng là
$\mu_G(q_b)$ trên các cặp hợp lệ $G$.

## Tương quan biến thiên trái–phải

Chiều thứ hai của hàng là tương quan Pearson giữa hai chuỗi hoạt động:

$$
\rho_b=\frac{\operatorname{mean}_G[(L_b-\bar L_b)(R_b-\bar R_b)]}
{\sigma_G(L_b)\sigma_G(R_b)}.
$$

Tương quan gần 1 nghĩa là hai phía tăng giảm cùng nhau theo thời gian; gần -1
nghĩa là một phía tăng khi phía kia giảm. Nó khác $q_b$: hai chuỗi có thể biến
thiên đồng thời nhưng mức tuyệt đối rất lệch, hoặc có mức cân bằng nhưng không
cùng nhịp.

Nếu có dưới hai quan sát hoặc độ lệch chuẩn một phía nhỏ hơn $10^{-8}$,
tương quan không xác định. Vector điền 0 nhưng `correlation_valid=false`, nhờ
đó không nhầm với tương quan hợp lệ đúng bằng 0. Ngưỡng $10^{-8}$ chỉ bảo vệ
phép chia số học, không được điều chỉnh theo lớp.

## Chuyển động hướng vào và ra

Với thành phần ngang $r_x$, mỗi tổng dưới đây cũng chia cho toàn diện tích
nửa ô tương ứng:

$$
L_p=\frac{\sum_{S_t\cap C_{b,L}}\max(r_x,0)}{A_{b,L}},\quad
L_n=\frac{\sum_{S_t\cap C_{b,L}}\max(-r_x,0)}{A_{b,L}},
$$

$$
R_p=\frac{\sum_{S_t\cap C_{b,R}}\max(r_x,0)}{A_{b,R}},\quad
R_n=\frac{\sum_{S_t\cap C_{b,R}}\max(-r_x,0)}{A_{b,R}}.
$$

Trong tọa độ ảnh, phía trái đi vào giữa có $r_x>0$, phía phải đi vào giữa có
$r_x<0$. Đặt $Z=L_p+L_n+R_p+R_n$:

$$
I_b(t)=\frac{2\min(L_p,R_n)}{\max(Z,\epsilon)},\qquad
O_b(t)=\frac{2\min(L_n,R_p)}{\max(Z,\epsilon)}.
$$

Phép `min` yêu cầu hai phía cùng tham gia; hệ số 2 đưa chỉ số cân bằng lý
tưởng về 1. $I_b$ và $O_b$ bằng 0 khi không có flow ngang. Vector lưu
$\mu_G(I_b)$ và $\mu_G(O_b)$, không lưu thứ tự từng pha.

## Thứ tự 24 chiều

Mỗi hàng $b=0..5$ lưu bốn giá trị:

```text
row_b_bilateral_balance_mean
row_b_left_right_correlation
row_b_inward_motion_mean
row_b_outward_motion_mean
```

Vector có thứ tự:

$$
C=[\mu(q_0),\rho_0,\mu(I_0),\mu(O_0),\ldots,
\mu(q_5),\rho_5,\mu(I_5),\mu(O_5)]\in\mathbb R^{24}.
$$

## Quy trình xử lý một video

1. Giải mã frame xám theo đúng thứ tự và xác nhận 25 FPS.
2. Tạo $M_t$, $\Omega_t$ và cờ hợp lệ chỉ từ chuỗi pixel.
3. Tính Farneback flow trên từng cặp liên tiếp.
4. Ước lượng $g_t$ từ phần giữa thân và tính $r_t$ như B.
5. Tạo $S_t$ bằng dilation 7 × 7, cắt trong hộp.
6. Chia hộp thành 6 × 2, tính $L,R,L_p,L_n,R_p,R_n$ bằng mẫu số toàn ô.
7. Tính chuỗi $q,I,O$, sau đó tổng hợp mean và correlation theo hàng.
8. Xuất vector 24 chiều cùng quality metadata, log và chẩn đoán.

Farneback dùng cùng cấu hình cố định với A/B: `pyr_scale=0.5`, `levels=3`,
`winsize=15`, `iterations=3`, `poly_n=5`, `poly_sigma=1.2`.

## Metadata chất lượng ngoài vector

Kết quả C lưu riêng:

- số frame/cặp, số và tỷ lệ vùng/cặp flow hợp lệ;
- số/tỷ lệ quan sát của từng hàng;
- cờ thống kê hàng và cờ tương quan hợp lệ;
- độ lệch chuẩn chuỗi hoạt động trái/phải;
- tỷ lệ diện tích mặt nạ hỗ trợ trung bình theo hàng.

Các trường này giúp phân biệt tương quan 0 hợp lệ với tương quan không xác
định, đồng thời chỉ ra hàng có ít vùng hỗ trợ. Chúng không thuộc 24 chiều và
không tự động trở thành tín hiệu xếp hạng.

## Ranh giới nội dung và metadata

`extract_feature_c()` chỉ nhận `GrayVideo`. Tách vùng, dilation, hộp, flow và
mọi phép tổng hợp chỉ nhận mảng pixel hoặc giá trị suy ra từ pixel. Đường dẫn
chỉ được lớp ngoài dùng để mở file và ghi log. FPS container chỉ kiểm tra giả
thiết lấy mẫu, không đi vào vector.

Tên thư mục hành động và mã người chỉ được script đánh giá đọc sau khi file
JSONL đã hoàn tất. Test tích hợp sao chép cùng video sang tên không liên quan
và xác nhận vector/quality không đổi.

## Ánh xạ sang mã nguồn

| Khối | Vị trí triển khai |
| --- | --- |
| Farneback và $g_t$ | `preprocessing/motion_flow.py` |
| $M_t$, $\Omega_t$ | `preprocessing/person_region.py` |
| Dilation, phép đo hai phía, vector C | `features/feature_c.py` |
| Tổng hợp thuần và correlation | `summarize_feature_c()` |
| CLI, log, hình minh họa | `scripts/extract_feature_c.py` |
| Đánh giá retrieval | `scripts/evaluate_feature_c.py` |

## Công việc đã thực hiện

1. Triển khai vector C 24 chiều với tên trường ổn định.
2. Triển khai dilation 7 × 7 bị chặn trong hộp và mẫu số toàn nửa ô.
3. Tách hàm tổng hợp thuần để kiểm thử cân bằng, tương quan, inward/outward và
   dữ liệu thiếu.
4. Bổ sung quality metadata, CLI song song, JSONL, log và contact sheet.
5. Bổ sung kiểm tra clip KTH thật và bất biến khi đổi tên file.

## Đầu vào, đầu ra và log mẫu

Đầu vào đại diện:

```text
data/raw/handclapping/person01_handclapping_d1.mp4
118 frame, 117 cặp, 160 × 120, 25 FPS
```

Lệnh:

```powershell
$env:PYTHONPATH = "src"
python scripts/extract_feature_c.py `
  data/raw/handclapping/person01_handclapping_d1.mp4 `
  --output outputs/extracted-features/feature-c/samples/handclapping.jsonl `
  --log-file outputs/intermediate-results/feature-c/logs/handclapping.log `
  --visualization-dir outputs/intermediate-results/feature-c/visualizations
```

Log mẫu:

```text
ok ...person01_handclapping_d1.mp4 frames=118 valid_motion=117/117
correlations=6/6 elapsed=2.875s
done completed=1 failed=0 elapsed=2.993s mean=2.993s/video
```

Vector mẫu, nhóm bốn số theo từng hàng:

```text
[0.721232, 0.911996, 0.224817, 0.356394,
 0.820533, 0.862031, 0.314940, 0.462200,
 0.698778, 0.897876, 0.148937, 0.406126,
 0.730075, 0.991006, 0.171689, 0.232981,
 0.791606, 0.995943, 0.104547, 0.152569,
 0.824318, 0.995788, 0.074331, 0.110409]
```

## Hình minh họa

Xanh lá là mặt nạ gốc, cam là phần hỗ trợ mở rộng, hộp xanh lam, lưới/trục
giữa màu vàng và mũi tên đỏ là relative flow trung bình của từng nửa ô:

- boxing (artifact cục bộ: `outputs/intermediate-results/feature-c/visualizations/boxing/person01_boxing_d1.png`)
- handclapping (artifact cục bộ: `outputs/intermediate-results/feature-c/visualizations/handclapping/person01_handclapping_d1.png`)
- handwaving (artifact cục bộ: `outputs/intermediate-results/feature-c/visualizations/handwaving/person01_handwaving_d1.png`)
- jogging (artifact cục bộ: `outputs/intermediate-results/feature-c/visualizations/jogging/person01_jogging_d1.png`)
- running (artifact cục bộ: `outputs/intermediate-results/feature-c/visualizations/running/person01_running_d1.png`)
- walking (artifact cục bộ: `outputs/intermediate-results/feature-c/visualizations/walking/person01_walking_d1.png`)

Ca thấp nhất chỉ có 7/174 cặp flow hợp lệ; xem
hình low-coverage (artifact cục bộ: `outputs/intermediate-results/feature-c/visualizations/low-coverage/handwaving/person22_handwaving_d2.png`).
Hộp/lưới chỉ xuất hiện ở frame đầu trong tám frame mẫu, đúng với các cờ
`valid=0` còn lại.

## Unit và integration test

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

Sáu test C kiểm tra giới hạn dilation, inward/outward nhân tạo, cân bằng và
tương quan, cờ tương quan không xác định, dữ liệu thiếu, clip KTH thật và bất
biến khi đổi tên. Sau khi thêm C, toàn bộ 20 test A–C/preprocessing đều đạt.

## Giới hạn lý thuyết và thực tế

- C chỉ dùng trục trái–phải của ảnh/hộp, không biết trái–phải giải phẫu khi
  người quay hướng khác.
- Chỉ số vào/ra không đo khoảng cách hay tiếp xúc thật của hai bàn tay.
- Mean và correlation gộp toàn video nên mất thứ tự pha; D mới bổ sung nhịp.
- Mặt nạ, hộp hoặc $g_t$ sai ảnh hưởng đồng thời cả hai phía.
- Dilation có thể lấy thêm nền sát người; mẫu số toàn ô giảm nhưng không loại
  hoàn toàn ảnh hưởng này.
- Tương quan cao chỉ nói hai chuỗi cùng biến thiên, không chứng minh hai bộ
  phận phối hợp về mặt sinh học.

Kết quả định lượng toàn dataset và retrieval nằm trong
[báo cáo đánh giá C](../06-evaluation/feature-c-evaluation.md): 599/599 video
hoàn thành và Precision@5 cross-person đạt 60,23%, so với ngẫu nhiên 16,67%.
