# Chuẩn hóa sáu khoảng cách A–F và tính trọng số có giải thích

> **Thí nghiệm lịch sử:** yêu cầu đủ sáu nhóm; không phải quality gate runtime
> hiện hành. Xem [công thức đang chạy](../05-similarity-search/runtime-search.md).

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

Ngày chạy: 20/11/2026. Thử nghiệm dùng đủ 599 vector của **mỗi** nhóm A(16), B(120), C(24), D(84), E(48), F(32) đã trích xuất từ video KTH. Mỗi kết quả được xếp hạng phải có **cả sáu khoảng cách thành phần**. Nhãn hành động và mã người chỉ dùng chia tập/đánh giá, không dùng để fit chuẩn hóa khoảng cách hoặc trọng số.

## Công thức đề xuất

Với query $q$, video kho $v$, nhóm $g\in\{A,\ldots,F\}$, gọi $J_g(q,v)$ là những chiều có phép đo hợp lệ ở cả hai video. Trên **20 người trong gallery** của mỗi lượt, fit mean và std cho từng chiều hợp lệ, rồi tính:

$$
z_{g,j}(x)=\frac{x_{g,j}-\mu_{g,j}}{\sigma_{g,j}},\qquad
d_g(q,v)=\sqrt{\frac{1}{|J_g|}\sum_{j\in J_g}(z_{g,j}(q)-z_{g,j}(v))^2}.
$$

Đây là bước **tính rời sáu cặp A–A, B–B, …, F–F**. Chia cho số chiều hợp lệ chung tránh để B 120 chiều tự mạnh hơn A 16 chiều chỉ vì dài hơn. Z-score xử lý khác biệt thang đo trong nhóm nhưng vẫn giữ độ lớn chuyển động của video; L2-normalize toàn vector sẽ xóa thông tin độ lớn đó. Số 0 điền thiếu luôn đi kèm mask và không được coi là phép đo 0 thật.

Sáu giá trị $d_g$ còn có phân bố khác nhau. Với mỗi lượt, lấy mẫu các **cặp video khác nhau trong gallery**, không xét nhãn, và đặt $m_g=\operatorname{median}(d_g)$. Chuẩn hóa khoảng cách thành:

$$
u_g(q,v)=\frac{d_g(q,v)}{m_g},\qquad
s_g(q,v)=2^{-u_g(q,v)}.
$$

Khi hai vector giống hệt nhau, $s_g=1$. Khi khoảng cách bằng trung vị cặp gallery, $s_g=0,5$; gấp đôi trung vị thì $s_g=0,25$. Như vậy sáu điểm nhóm nằm trên thang 0–1 có cùng mốc diễn giải **tương đối với kho hiện tại**. Đây không phải xác suất hai video cùng hành động, cũng không phải “phần trăm giống nhau” đã hiệu chỉnh với con người.

Điểm cuối:

$$
S(q,v)=\sum_{g\in\{A,\ldots,F\}}w_gs_g(q,v),\qquad
\sum_g w_g=1.
$$

**S càng lớn thì xếp càng gần.** Giao thức hiện tại yêu cầu cả sáu nhóm của cả hai video đủ dữ liệu và mỗi cặp có ≥50% chiều hợp lệ chung theo nhóm. Sàn support 70% giữ nguyên trọng số thiết kế cũ cho **cả bốn cấu hình**, để so cùng tập ứng viên. Một số chiều riêng lẻ vẫn có thể thiếu; tỷ lệ này được log theo từng cặp. Nếu thiếu cả nhóm, không âm thầm bỏ nhóm khỏi tổng.

## Vì sao chọn trọng số này

Trọng số đề xuất là **prior theo ý nghĩa nội dung**, đặt trước khi xem kết quả của lần chạy này:

| Nhóm | Prior chưa chuẩn hóa | Trọng số cuối | Lý do |
| --- | ---: | ---: | --- |
| A — tịnh tiến toàn thân | 1 | **0,16** | Tách vận động đi/chạy qua cảnh khỏi cử động tại chỗ; cũng chịu nhiễu hộp/flow |
| B — vị trí, hướng, cường độ cử động | 2 | **0,32** | Tín hiệu chính về cử động ở đâu và theo hướng nào; đủ cả hướng và mức |
| C — phối hợp hai phía | 1 | **0,16** | Hữu ích cho vỗ tay/boxing/vẫy tay nhưng chỉ mô tả quan hệ hai nửa |
| D — nhịp và diễn biến thời gian | 1,5 | **0,24** | Bổ sung thông tin mà histogram B đã gộp mất; quan trọng cho đi/chạy |
| E — hình chiếu và mức xám | 0,25 | **0,04** | Tư thế có ích, nhưng mức xám dễ đổi theo trang phục/ánh sáng |
| F — thay đổi ảnh quanh người | 0,5 | **0,08** | Bắt chuyển động ngoài hộp, nhưng cũng dễ chứa nền/bóng/rung |

Tổng prior là 6,25, nên trọng số là prior chia 6,25. Số chiều **không** được dùng làm trọng số. B được ưu tiên vì là mô tả cử động chi tiết nhất; D được giữ cao vì nhịp có thể tách những hành động di chuyển gần nhau. E và F thấp vì đặc tả của chúng ghi nhận nguồn biến thiên ngoài hành động. Đây là **lựa chọn có lý do**, không phải bộ hệ số tối ưu đã chứng minh.

Để kiểm tra ảnh hưởng chất lượng phép đo, tôi còn thử $w_g\propto\text{prior}_g\,r_g$, trong đó $r_g$ là **tỷ lệ video gallery đủ dùng × tỷ lệ chiều hợp lệ trung bình trên những video đủ dùng**. $r_g$ không dùng nhãn. Trung bình năm lượt, D có $r_D\approx0,690$, các nhóm còn lại khoảng 0,929–0,932; sau điều chỉnh, trọng số gần A 0,171; B 0,341; C 0,171; D 0,190; E 0,043; F 0,085. Việc giảm D thêm sau quality gate không cải thiện kết quả ở thử nghiệm này, vì vậy tôi giữ bộ prior theo ý nghĩa ở bảng trên làm đề xuất chính và dùng quality gate để xử lý D thiếu tin cậy.

## Số liệu chuẩn hóa từ chính dataset

Mỗi lượt chọn 64 video query và 64 ứng viên khác video trong gallery để ước lượng phân bố khoảng cách, tối đa 4.096 cặp/lượt; chỉ lấy cặp đo được. Seed là `20261120 + fold`. Trung vị $m_g$ trung bình năm lượt và khoảng biến thiên:

| Nhóm | $m_g$ trung bình | Min–max qua 5 lượt | $r_g$ trung bình |
| --- | ---: | ---: | ---: |
| A | 1,117 | 1,053–1,198 | 0,932 |
| B | 1,365 | 1,349–1,376 | 0,929 |
| C | 1,252 | 1,228–1,273 | 0,931 |
| D | 1,295 | 1,272–1,318 | 0,690 |
| E | 1,278 | 1,253–1,300 | 0,932 |
| F | 1,074 | 0,994–1,149 | 0,932 |

Ví dụ ở lượt 0, A có mốc 1,198 và B có mốc 1,360. Khoảng cách thô A=1,198 và B=1,360 đều trở thành $u=1$ và $s=0,5$, thay vì bị cộng như hai con số có cùng thang đo. Mốc được fit **riêng mỗi lượt chỉ từ gallery**, cùng với mean/std từng chiều; query không tham gia fit. Các giá trị mốc, phân vị 10/90%, số cặp hợp lệ và mean/std của toàn bộ 324 chiều có trong `fold_profiles.json`.

## Kết quả kiểm tra bốn cấu hình

Chia người thành năm lượt: năm người làm query, 20 người còn lại làm gallery; tổng 599 query, đủ 25 người và sáu hành động. Tất cả cấu hình yêu cầu cả sáu nhóm. Query bị từ chối nhận 0 trong Precision@5/mAP@5; các chỗ trống của Top-5 được tính không liên quan.

| Cấu hình | Quy tắc kết hợp | Query trả đủ Top-5 | Top-1 | P@5 toàn bộ | mAP@5 toàn bộ | P@5 trên 500 query phục vụ |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Khoảng cách thô theo thiết kế cũ | RMS z-score, trọng số `1:1:1:1:0,5:1`, điểm thấp hơn tốt hơn | 500/599 | 75,46% | 69,72% | 66,54% | 83,52% |
| Chuẩn hóa $s_g$, sáu trọng số bằng nhau | Mỗi $w_g=1/6$ | 500/599 | 75,79% | 68,95% | 65,59% | 82,60% |
| **Chuẩn hóa $s_g$, prior theo nội dung** | **`0,16:0,32:0,16:0,24:0,04:0,08`** | 500/599 | 75,63% | **71,52%** | **68,55%** | **85,68%** |
| Chuẩn hóa $s_g$, prior × độ tin cậy | Trọng số biến đổi nhẹ theo gallery mỗi lượt | 500/599 | **75,79%** | 70,95% | 68,08% | 85,00% |

So với công thức thô, prior theo nội dung tăng **1,80 điểm phần trăm P@5**. Bootstrap lấy mẫu lại theo người (20.000 mẫu, seed `20261120`) cho khoảng mô tả 95% **+1,10 đến +2,57 điểm**, 22/25 người tăng và ba người giảm. Trọng số bằng nhau giảm 0,77 điểm so với công thức thô; prior × độ tin cậy tăng 1,24 điểm. Vì cùng tập KTH đã được dùng để xem/chỉnh bộ trích xuất, đây là đánh giá thăm dò, không phải bằng chứng khái quát ra video ngoài KTH.

99/599 query không đủ sáu nhóm: 58 query chỉ thiếu D, 41 query thiếu chất lượng ở cả sáu. Mọi query được phục vụ trả đủ Top-5. Đó là cái giá trực tiếp của yêu cầu dùng cả sáu vector. Nếu muốn tăng độ phủ, cần cải thiện phép trích D hoặc quy định một chế độ thiếu nhóm riêng, không âm thầm tính thiếu trong cấu hình này.

## Kiểm tra theo sáu hành động

P@5 dưới đây tính cả query bị từ chối là 0. `Phục vụ` giống nhau cho cả bốn cấu hình.

| Hành động | Query | Phục vụ | Công thức thô | Bằng nhau | Prior nội dung | Prior × tin cậy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| boxing | 100 | 80 | 74,60% | 74,20% | 74,60% | 74,60% |
| handclapping | 99 | 79 | 73,33% | 73,74% | 73,94% | 73,13% |
| handwaving | 100 | 88 | 85,40% | 85,20% | 86,80% | 86,60% |
| jogging | 100 | 90 | 66,20% | 64,20% | 71,00% | 70,00% |
| running | 100 | 70 | 36,00% | 35,40% | 37,00% | 36,60% |
| walking | 100 | 93 | 82,80% | 81,00% | 85,80% | 84,80% |

Prior giúp nhiều nhất ở jogging và walking; running vẫn thấp vì 30/100 query running không đạt gate sáu nhóm và running/jogging còn gần nhau về chuyển động. Không nên dựa vào P@5 tổng để nói mọi lớp đều được cải thiện.

## Kiểm tra đủ 25 người

Mỗi người có 24 query, riêng person13 có 23. P@5 tính query không phục vụ là 0.

| Người | Phục vụ / query | Công thức thô | Bằng nhau | Prior nội dung | Prior × tin cậy |
| --- | ---: | ---: | ---: | ---: | ---: |
| 01 | 21/24 | 75,83% | 73,33% | 78,33% | 77,50% |
| 02 | 24/24 | 74,17% | 74,17% | 75,83% | 75,00% |
| 03 | 23/24 | 82,50% | 82,50% | 83,33% | 83,33% |
| 04 | 17/24 | 61,67% | 60,00% | 62,50% | 62,50% |
| 05 | 18/24 | 53,33% | 51,67% | 55,00% | 54,17% |
| 06 | 24/24 | 80,00% | 82,50% | 87,50% | 84,17% |
| 07 | 19/24 | 73,33% | 71,67% | 74,17% | 73,33% |
| 08 | 23/24 | 74,17% | 72,50% | 76,67% | 75,83% |
| 09 | 20/24 | 66,67% | 64,17% | 70,83% | 70,00% |
| 10 | 22/24 | 77,50% | 76,67% | 80,00% | 80,83% |
| 11 | 19/24 | 69,17% | 67,50% | 70,00% | 70,00% |
| 12 | 19/24 | 65,83% | 64,17% | 70,83% | 65,83% |
| 13 | 17/23 | 53,04% | 56,52% | 56,52% | 56,52% |
| 14 | 9/24 | 30,00% | 30,83% | 30,00% | 30,00% |
| 15 | 22/24 | 80,83% | 78,33% | 81,67% | 81,67% |
| 16 | 10/24 | 40,83% | 40,83% | 41,67% | 41,67% |
| 17 | 20/24 | 76,67% | 75,00% | 78,33% | 78,33% |
| 18 | 21/24 | 74,17% | 70,83% | 75,00% | 73,33% |
| 19 | 24/24 | 85,83% | 86,67% | 87,50% | 88,33% |
| 20 | 23/24 | 82,50% | 81,67% | 80,00% | 80,00% |
| 21 | 21/24 | 75,00% | 73,33% | 77,50% | 76,67% |
| 22 | 19/24 | 67,50% | 68,33% | 69,17% | 70,00% |
| 23 | 22/24 | 81,67% | 80,83% | 81,67% | 82,50% |
| 24 | 22/24 | 72,50% | 71,67% | 74,17% | 74,17% |
| 25 | 21/24 | 67,50% | 67,50% | 69,17% | 67,50% |

Người 14 và 16 có nhiều video không đủ chất lượng để dùng sáu nhóm. Tăng/giảm trọng số không sửa được nguồn phép đo thiếu; cần xem lại mask/flow và D của các clip này.

## Một phép tính trung gian cụ thể

Query `handclapping/person01_handclapping_d1.mp4`, kết quả đầu của cấu hình **prior nội dung được đề xuất** là một clip handclapping của person02. Ở lượt 0, các khoảng cách thô A–F lần lượt là **0,180; 0,790; 0,649; 1,065; 0,760; 0,080**. Sau chia cho trung vị từng nhóm: **0,150; 0,581; 0,521; 0,808; 0,586; 0,069**. Đổi sang $s_g=2^{-u_g}$: **0,901; 0,669; 0,697; 0,571; 0,666; 0,953**. Nhân trọng số `0,16:0,32:0,16:0,24:0,04:0,08`, sáu phần đóng góp là **0,144; 0,214; 0,111; 0,137; 0,027; 0,076**; tổng $S=0,710$. Log lưu đủ số chưa làm tròn và support=1,00. Đây là cách đọc từng bước từ vector đến điểm cuối, không cần dùng nhãn để tính điểm.

## File kết quả và kiểm tra

- summary.json (artifact cục bộ: `outputs/evaluation/weighted-similarity/summary.json`): giao thức, SHA-256 sáu JSONL, metric tổng, từng lớp/người/lượt, nguyên nhân từ chối, ma trận nhầm Top-1 và bootstrap.
- fold_profiles.json (artifact cục bộ: `outputs/evaluation/weighted-similarity/fold_profiles.json`): năm bộ mean/std theo chiều, phân vị khoảng cách, trung vị $m_g$, reliability $r_g$, trọng số từng cấu hình và số cặp lấy mẫu.
- query_results.jsonl (artifact cục bộ: `outputs/evaluation/weighted-similarity/query_results.jsonl`): 2.396 dòng = 599 query × 4 cấu hình; từng Top-5 có sáu khoảng cách thô, sáu khoảng cách chuẩn hóa, sáu điểm nhóm, sáu phần đóng góp, support và tỷ lệ chiều hợp lệ chung.

Chạy lại:

```powershell
python scripts/evaluate_weighted_similarity.py
python -m unittest discover -s tests -p test_weighted_similarity.py -v
```

Script kiểm tra đủ 599 video, 25 người, sáu lớp, không rò người từ query sang gallery, mỗi hit có sáu khoảng cách và đủ 2.396 kết quả. Ba kiểm thử cho phép cộng trọng số, cách chuẩn hóa (2^{-u}\) và việc từ chối query thiếu nhóm đều đạt. Các file `outputs/` bị Git bỏ qua; cần giữ cùng báo cáo để truy vết.
