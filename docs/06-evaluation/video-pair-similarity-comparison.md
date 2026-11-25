# So sánh cách tính độ tương đồng giữa hai video

> **Phân tích lịch sử ngày 23/11/2026.** Giữ để giải thích lựa chọn công thức;
> ngưỡng và xếp hạng hiện hành theo [runtime-search](../05-similarity-search/runtime-search.md).

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

Ngày kiểm chứng lại: 23/11/2026.

## Kết luận ưu tiên

Với dataset và sáu bộ đặc trưng hiện tại, lựa chọn ưu tiên là **tính khoảng cách
riêng cho A–F, chuẩn hóa từng khoảng cách theo gallery, đổi thành điểm tương đồng
và late-fusion bằng trọng số theo ý nghĩa nội dung**. Không ghép thẳng 324 chiều
rồi mới tính một khoảng cách duy nhất.

Trọng số đề xuất theo thứ tự A:B:C:D:E:F là:

$$
(0{,}16; 0{,}32; 0{,}16; 0{,}24; 0{,}04; 0{,}08).
$$

Cấu hình này đạt P@5 **71,52%**, mAP@5 **68,55%** trên toàn bộ 599 query và
P@5 **85,68%** trên 500 query đủ chất lượng. Kết quả chạy lại khớp hoàn toàn với
lần chạy 20/11/2026 theo SHA-256 đầu vào và toàn bộ bảng tổng hợp.

## “Tương đồng” được hiểu là gì?

Mục tiêu vận hành là: hai video gần nhau nếu **nội dung vận động của người** gần
nhau theo A–D/F, có E hỗ trợ về hình dạng/phân bố mức xám. Tên file, thư mục,
nhãn hành động và mã người không đi vào công thức. Nhãn chỉ được dùng sau khi
xếp hạng để tính metric thực nghiệm.

Vì sáu nhóm trả lời các câu hỏi khác nhau và có số chiều rất khác nhau, một hàm
tương đồng phải giải quyết đồng thời ba vấn đề:

1. các chiều có đơn vị và độ phân tán khác nhau;
2. B có 120 chiều và D có 84 chiều, không được tự lấn át A 16 chiều chỉ vì dài hơn;
3. số 0 điền thiếu không được hiểu thành phép đo chuyển động bằng 0.

## Công thức đề xuất cho một cặp video

Với query $q$, ứng viên $v$ và nhóm $g\in\{A,\ldots,F\}$:

1. Fit $\mu_{g,j},\sigma_{g,j}$ trên **gallery**, chỉ từ phép đo hợp lệ. Không
   dùng query, nhãn hoặc mã người khi fit.
2. Chuẩn hóa từng chiều:

$$
z_{g,j}(x)=\frac{x_{g,j}-\mu_{g,j}}{\sigma_{g,j}}.
$$

3. Gọi $J_g(q,v)$ là tập chiều hợp lệ ở cả hai video. Khoảng cách nhóm là RMS
   Euclidean có mask:

$$
d_g(q,v)=\sqrt{\frac{1}{|J_g|}\sum_{j\in J_g}
\left(z_{g,j}(q)-z_{g,j}(v)\right)^2}.
$$

4. Lấy $m_g$ là trung vị khoảng cách của các cặp gallery, không xét nhãn. Đổi
   $d_g$ sang cùng một thang:

$$
u_g(q,v)=\frac{d_g(q,v)}{m_g},\qquad
s_g(q,v)=2^{-u_g(q,v)}.
$$

5. Điểm cuối:

$$
S(q,v)=0{,}16s_A+0{,}32s_B+0{,}16s_C+0{,}24s_D+0{,}04s_E+0{,}08s_F.
$$

$S$ càng lớn thì hai video càng gần. $S=1$ khi sáu khoảng cách đều bằng 0;
$d_g=m_g$ thì $s_g=0{,}5$. Tuy vậy, $S$ **không phải xác suất** và không được
hiển thị là “80% cùng hành động”. Nó là điểm tương đồng tương đối với search
profile/gallery đã dùng để fit.

Phiên bản nghiêm ngặt hiện tại chỉ trả điểm khi cả sáu nhóm đủ chất lượng, mỗi
nhóm có ít nhất 25 quan sát, tỷ lệ quan sát ít nhất 50% và cặp có ít nhất 50%
chiều nhóm hợp lệ chung. Thiếu nhóm phải trả `insufficient_features`, không tự
co lại trọng số vì điểm từ hai tập nhóm khác nhau sẽ không còn cùng thang.

## Cơ sở từ tính chất từng nhóm

| Nhóm | Nội dung chính | Vai trò trong similarity | Lý do trọng số |
| --- | --- | --- | --- |
| A (16) | Dịch chuyển toàn vùng người | Giữ biên độ/tịnh tiến toàn thân | Hữu ích cho đi/chạy nhưng nhạy với bbox và flow: 0,16 |
| B (120) | Vị trí, hướng và cường độ cử động | Tín hiệu cục bộ giàu nhất | Tín hiệu chính về cử động xảy ra ở đâu và theo hướng nào: 0,32 |
| C (24) | Phối hợp hai phía | Bổ sung quan hệ trái–phải | Hữu ích cho boxing/vỗ tay/vẫy tay nhưng phạm vi hẹp hơn B: 0,16 |
| D (84) | Nhịp và diễn biến thời gian | Bù thông tin thời gian B đã tổng hợp mất | Quan trọng cho walking/jogging/running, nhưng coverage thấp hơn: 0,24 kèm quality gate |
| E (48) | Hình chiếu và mức xám | Tín hiệu hình dạng/ngoại hình bổ trợ | Dễ đổi theo người, trang phục và ánh sáng: 0,04 |
| F (32) | Thay đổi ảnh quanh người | Bổ sung chuyển động ngoài hộp | Có thể chứa bóng/nền và rung: 0,08 |

Z-score cần thiết vì khoảng cách Euclidean nhạy với thang đo. Tính riêng từng
nhóm rồi late-fusion giữ cho số chiều không trở thành trọng số ngầm. Dùng trung
vị khoảng cách gallery tạo mốc chung bền hơn mean trước các cặp xa bất thường.
Không L2-normalize toàn vector vì cosine/unit norm sẽ loại bỏ một phần thông tin
về **độ lớn chuyển động**, trong khi A, B và F cố ý lưu đại lượng này.

## Giao thức thực nghiệm

- 599 clip KTH đã trích đủ A(16), B(120), C(24), D(84), E(48), F(32); sáu hành
  động, 25 người, bốn điều kiện quay.
- 5-fold theo người: mỗi lượt giữ 5 người làm query, 20 người làm gallery. Không
  có cùng người ở hai phía.
- Mean/std, median khoảng cách và mọi hiệu chỉnh chỉ fit trên gallery của lượt.
- Nhãn chỉ dùng tính Top-1, Hit@5, Precision@5 và mAP@5 sau xếp hạng.
- Query không đủ chất lượng nhận 0 trong metric toàn bộ; không chỉ báo cáo các
  query dễ đã được phục vụ.
- Chênh lệch được bootstrap theo cụm người, 20.000 mẫu, seed `20261120`.
- Random baseline giải tích dùng cùng số ứng viên/lớp của từng fold.

Random ranking có Top-1/P@5 kỳ vọng **16,67%**, Hit@5 **59,98%** và mAP@5
**9,10%**. Vì Hit@5 ngẫu nhiên đã gần 60% do có nhiều video liên quan trong
gallery, P@5 và mAP@5 có ý nghĩa phân biệt phương án hơn Hit@5.

## Kết quả và thứ tự ưu tiên

Hai họ thí nghiệm được chạy trên cùng input và cùng phép chia người. Họ thứ nhất
so loại khoảng cách với trọng số thiết kế cũ; họ thứ hai giữ RMS Euclidean theo
nhóm rồi so cách hiệu chỉnh/thay trọng số. Bảng dưới xếp theo ưu tiên sử dụng,
không chỉ theo một con số đơn lẻ.

| Ưu tiên | Phương án | Query phục vụ | P@5 toàn bộ | mAP@5 toàn bộ | Kết luận |
| ---: | --- | ---: | ---: | ---: | --- |
| **1** | **RMS Euclidean theo nhóm + median calibration + prior nội dung** | 500/599 | **71,52%** | **68,55%** | Tốt nhất tổng thể; giải thích được; giữ độ lớn chuyển động |
| **2** | Như trên, prior × reliability của gallery | 500/599 | 70,95% | 68,08% | Phương án dự phòng khi chất lượng extractor đổi; hiện giảm D quá mức |
| **3** | RMS Euclidean theo nhóm, trọng số thô `1:1:1:1:0,5:1` | 500/599 | 69,72% | 66,54% | Baseline đơn giản, ổn định, nhưng sáu khoảng cách chưa cùng thang |
| **4** | Cosine theo từng nhóm rồi fusion | 500/599 | 69,78% | 65,92% | P@5 gần Euclidean nhưng mAP thấp hơn; bỏ thông tin độ lớn |
| **5** | Hellinger cho histogram B, Euclidean cho phần còn lại | 498/599 | 69,62% | 66,33% | Có cơ sở cho histogram nhưng không cải thiện tổng và giảm coverage |
| **6** | Ghép 324 chiều rồi RMS Euclidean | 500/599 | 68,38% | 64,90% | Không chọn: số chiều B/D trở thành trọng số ngầm |

Cấu hình ưu tiên 1 tăng **1,80 điểm phần trăm P@5** so với baseline ưu tiên 3.
Khoảng bootstrap 95% là **+1,10 đến +2,57 điểm**; 22/25 người tăng và ba người
giảm. Trái lại, ghép 324 chiều thấp hơn Euclidean theo nhóm **1,34 điểm P@5**,
khoảng bootstrap **-2,54 đến -0,17 điểm**.

Cosine chỉ hơn Euclidean thô 0,07 điểm P@5, với khoảng **-1,03 đến +1,20** chứa
0; chưa có căn cứ nói cosine tốt hơn. Hellinger thay riêng B chênh -0,10 điểm,
khoảng **-0,83 đến +0,67**, cũng không có lợi ích rõ.

## Kết quả theo hành động của phương án ưu tiên 1

| Hành động | Query phục vụ / tổng | P@5 toàn bộ |
| --- | ---: | ---: |
| boxing | 80/100 | 74,60% |
| handclapping | 79/99 | 73,94% |
| handwaving | 88/100 | 86,80% |
| jogging | 90/100 | 71,00% |
| running | 70/100 | 37,00% |
| walking | 93/100 | 85,80% |

Running là điểm yếu rõ nhất: 30/100 query không đạt gate sáu nhóm và các video
được phục vụ vẫn dễ gần jogging. Tổng cộng 99/599 query bị từ chối; 58 query chỉ
thiếu D, 41 query thiếu chất lượng đồng thời ở cả sáu nhóm. Vì vậy, ưu tiên cải
thiện tiếp theo là **coverage/mask/flow của D**, không phải thêm một metric phức
tạp để che dữ liệu thiếu.

## Các hướng chưa ưu tiên

1. **Mahalanobis/metric learning:** có thể học tương quan giữa các chiều và tối
   ưu trực tiếp thứ hạng, nhưng 324 chiều trên 599 clip dễ học cả đặc thù người,
   nền và điều kiện quay. Chỉ nên thử sau khi có tập development và test ngoài
   KTH tách biệt, regularization và nested cross-validation.
2. **DTW trên chuỗi frame:** hợp lý nếu lưu chuỗi thời gian trước tổng hợp. Vector
   A–F hiện tại đã gộp thời gian thành thống kê; áp DTW lên 324 giá trị không có
   ý nghĩa thứ tự thời gian.
3. **Tự bỏ nhóm thiếu rồi chuẩn hóa lại trọng số:** tăng coverage nhưng tạo các
   điểm không cùng thang và có thể thưởng cho ứng viên ít bằng chứng. Nếu cần,
   phải định nghĩa một profile fallback riêng và benchmark riêng.

## Tài liệu lý thuyết và bằng chứng liên quan

- [Schüldt, Laptev và Caputo — KTH Human Actions](https://www.cs.sfu.ca/~mori/courses/cmpt888/summer10/papers/schuldt_icpr04.pdf): dataset gốc có sáu hành động, 25 người và bốn kịch bản quay.
- [scikit-learn — StandardScaler](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.StandardScaler.html): cơ sở chuẩn hóa mean/std khi các chiều có thang và phương sai khác nhau.
- [scikit-learn — cosine similarity](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.cosine_similarity.html): cosine là dot product sau chuẩn hóa độ dài, giải thích vì sao nó bỏ độ lớn vector.
- [OpenCV — histogram comparison](https://docs.opencv.org/3.0.0/d6/dc7/group__imgproc__hist.html): công thức Hellinger/Bhattacharyya cho histogram.
- [A comparison of score, rank and probability-based fusion methods for video retrieval](https://doras.dcu.ie/269/1/lncs_3568.pdf): late fusion chấm riêng các luồng đặc trưng rồi kết hợp điểm.
- [Lim và Lanckriet — Mahalanobis metric learning for ranking](https://proceedings.mlr.press/v32/lim14.html): hướng metric learning tối ưu phần đầu bảng xếp hạng, phù hợp làm nghiên cứu sau khi có tập kiểm chứng độc lập.

## Khả năng tái lập

Mã và báo cáo chi tiết:

- [`scripts/evaluate_similarity_scenarios.py`](../../scripts/evaluate_similarity_scenarios.py)
- [`scripts/evaluate_weighted_similarity.py`](../../scripts/evaluate_weighted_similarity.py)
- [`similarity-scenarios.md`](similarity-scenarios.md)
- [`weighted-similarity.md`](weighted-similarity.md)
- summary.json (artifact cục bộ: `outputs/evaluation/weighted-similarity/summary.json`)

Lệnh đã chạy lại:

```powershell
python -m unittest tests.test_similarity_scenarios tests.test_weighted_similarity -v
python scripts/evaluate_similarity_scenarios.py --input-root outputs/extracted-features --output tmp/similarity-recheck-20261123/scenarios
python scripts/evaluate_weighted_similarity.py --input-root outputs/extracted-features --output tmp/similarity-recheck-20261123/weighted
```

Chín unit test đều đạt. Hai lần benchmark chạy lại sinh đúng kết quả tổng hợp và
đúng SHA-256 đầu vào so với artifact đã lưu. Không có file nào trong
`docs/00-source-documents`, `docs/01-dataset` hoặc `docs/02-features` bị sửa.
