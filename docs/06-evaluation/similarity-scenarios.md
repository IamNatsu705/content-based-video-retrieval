# Đánh giá bốn cách đo tương đồng bằng đủ sáu vector A–F

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

Đây là thí nghiệm lịch sử, giữ làm đối chứng các loại khoảng cách. Thử nghiệm tiếp
theo nằm trong [báo cáo trọng số](weighted-similarity.md); thuật toán hiện hành ở
[runtime-search](../05-similarity-search/runtime-search.md), không bắt buộc đủ sáu nhóm như protocol dưới đây.

Ngày chạy: 20/11/2026. Đây là kết quả truy hồi từ sáu JSONL đã trích xuất, không phải thời gian trích xuất video hay chạy API/CSDL.

## Giao thức

- Ghép đúng 599 video theo đường dẫn từ cả sáu nhóm A(16), B(120), C(24), D(84), E(48), F(32): tổng 324 chiều. Nguồn gồm 25 người và 6 hành động. Mỗi kết quả được xếp hạng **bắt buộc có khoảng cách của cả sáu nhóm**; script kiểm tra điều này cho mọi vị trí Top-5.
- Chia năm lượt theo mã người: mỗi lượt năm người làm query, 20 người còn lại làm gallery (479 hoặc 480 video). Tổng 599 query; mỗi người xuất hiện đúng một lượt. Nhãn chỉ dùng tính metric sau xếp hạng.
- Fit mean/std z-score trên các quan sát hợp lệ trong gallery của từng lượt. Không fit trên query, không dùng số 0 điền thiếu. Bỏ chiều có dưới hai quan sát hoặc std ≤ `1e-8`. Cả 324 chiều đều hoạt động trong từng lượt, nhưng từng video có thể thiếu vài chiều.
- Mỗi nhóm của query và ứng viên phải có ≥25 quan sát, độ phủ ≥50%, ít nhất 50% chiều nhóm hợp lệ; giữa cặp phải có ≥50% chiều hợp lệ chung. Cả **sáu nhóm** đều phải đạt. Support chung ≥70%; thiếu kết quả được tính 0 trong P@5/mAP@5.
- Trọng số A:B:C:D:E:F khi cộng khoảng cách nhóm là `1:1:1:1:0,5:1`. Đây là lựa chọn thiết kế cố định. Kịch bản ghép 324 chiều dùng một RMS Euclidean chung nên số chiều nhiều hơn tự có ảnh hưởng lớn hơn.

Bốn kịch bản đều dùng A–F: **(1)** RMS Euclidean sau z-score trong từng nhóm rồi trung bình có trọng số; **(2)** `1 − cosine` trong từng nhóm rồi trung bình có trọng số; **(3)** như (1), nhưng B dùng Hellinger trên 96 bin histogram và RMS Euclidean trên 24 chiều cường độ, hai phần chia cho trung vị khoảng cách cặp gallery của lượt rồi chia đều; **(4)** RMS Euclidean trên toàn bộ các chiều hợp lệ chung của vector ghép 324 chiều, với điều kiện từng nhóm đều đạt gate.

## Kết quả trên toàn bộ 599 query

| Kịch bản | Trả đủ Top-5 | Top-1 | Hit@5 | Precision@5 | mAP@5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| A–F: Euclidean theo nhóm | 500/599 | 75,46% | 82,30% | 69,72% | 66,54% |
| A–F: cosine theo nhóm | 500/599 | 73,79% | 83,14% | 69,78% | 65,92% |
| A–F: Hellinger ở B | 498/599 | 75,29% | 82,30% | 69,62% | 66,33% |
| A–F: Euclidean ghép 324 chiều | 500/599 | 74,79% | 81,97% | 68,38% | 64,90% |

**Yêu cầu đủ sáu nhóm làm 99 query không được phục vụ**: 41 query thiếu chất lượng ở cả sáu nhóm và 58 query chỉ thiếu D. Hellinger mất thêm hai query vì histogram B thiếu ô. Ba kịch bản còn lại phục vụ 500/599 query; Hellinger phục vụ 498/599. Query không phục vụ nhận 0 điểm ở bảng trên. Tất cả query được phục vụ đều trả đủ năm vị trí.

Trên cùng **498 query** được phục vụ bởi cả bốn kịch bản, Precision@5 là A–F: Euclidean theo nhóm **83,61%**; A–F: cosine theo nhóm **83,73%**; A–F: Hellinger ở B **83,73%**; A–F: Euclidean ghép 324 chiều **81,85%**. Đây là phép đối chiếu cùng query; bảng toàn bộ phản ánh thêm khả năng phục vụ.

Chênh lệch P@5 so với Euclidean theo nhóm, dùng bootstrap lấy mẫu lại theo **25 người** (20.000 mẫu, seed `20261120`):

| Kịch bản | Hiệu P@5 | Khoảng phân vị 95% | Người tăng / giảm |
| --- | ---: | ---: | ---: |
| A–F: cosine theo nhóm | +0,07 điểm | -1,03 đến +1,20 điểm | 11 / 13 |
| A–F: Hellinger ở B | -0,10 điểm | -0,83 đến +0,67 điểm | 12 / 13 |
| A–F: Euclidean ghép 324 chiều | -1,34 điểm | -2,54 đến -0,17 điểm | 8 / 16 |

Khoảng này chỉ đo độ biến thiên theo người trong bộ KTH hiện có. Bộ trích xuất A–F trước đây đã được xem/điều chỉnh trên cùng dataset, nên đây chưa phải kiểm chứng ngoại bộ hoàn toàn chưa chạm dữ liệu.

## Đủ sáu loại vận động

Precision@5 tính cả query bị từ chối là 0; số query mỗi lớp có trong bảng. Các lớp jogging/running vẫn khó phân biệt khi đòi đủ sáu nhóm.

| Hành động | Query | Phục vụ Euclidean | Phục vụ Hellinger | Euclidean nhóm | Cosine nhóm | Hellinger ở B | Euclidean 324 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| boxing | 100 | 80 | 78 | 74,60% | 73,40% | 73,80% | 73,60% |
| handclapping | 99 | 79 | 79 | 73,33% | 72,53% | 74,34% | 72,53% |
| handwaving | 100 | 88 | 88 | 85,40% | 85,20% | 84,00% | 84,80% |
| jogging | 100 | 90 | 90 | 66,20% | 62,40% | 65,00% | 63,00% |
| running | 100 | 70 | 70 | 36,00% | 47,40% | 37,80% | 33,20% |
| walking | 100 | 93 | 93 | 82,80% | 77,80% | 82,80% | 83,20% |

Cosine có P@5 cao hơn trên running nhưng thấp hơn trên jogging và walking. Euclidean theo nhóm có mAP@5 tổng cao nhất; cosine nhỉnh hơn 0,07 điểm P@5 tổng. Khoảng bootstrap của hiệu này bao gồm 0, nên chưa có căn cứ mạnh để khẳng định một trong hai hơn về P@5 tổng.

## Đủ 25 người

Mỗi người có 24 clip, riêng person13 có 23. `Phục vụ` là số query của Euclidean theo nhóm; Hellinger có thể thấp hơn hai query. P@5 trong bảng vẫn tính các query không phục vụ là 0.

| Người | Query | Phục vụ | Euclidean nhóm | Cosine nhóm | Hellinger ở B | Euclidean 324 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| person01 | 24 | 21 | 75,83% | 73,33% | 73,33% | 75,00% |
| person02 | 24 | 24 | 74,17% | 79,17% | 73,33% | 74,17% |
| person03 | 24 | 23 | 82,50% | 83,33% | 84,17% | 79,17% |
| person04 | 24 | 17 | 61,67% | 61,67% | 60,83% | 64,17% |
| person05 | 24 | 18 | 53,33% | 50,83% | 52,50% | 55,00% |
| person06 | 24 | 24 | 80,00% | 84,17% | 85,00% | 83,33% |
| person07 | 24 | 19 | 73,33% | 72,50% | 72,50% | 69,17% |
| person08 | 24 | 23 | 74,17% | 73,33% | 72,50% | 76,67% |
| person09 | 24 | 20 | 66,67% | 62,50% | 65,83% | 71,67% |
| person10 | 24 | 22 | 77,50% | 75,00% | 79,17% | 75,83% |
| person11 | 24 | 19 | 69,17% | 69,17% | 68,33% | 65,00% |
| person12 | 24 | 19 | 65,83% | 68,33% | 65,00% | 64,17% |
| person13 | 23 | 17 | 53,04% | 52,17% | 53,04% | 46,09% |
| person14 | 24 | 9 | 30,00% | 29,17% | 25,00% | 31,67% |
| person15 | 24 | 22 | 80,83% | 87,50% | 78,33% | 75,00% |
| person16 | 24 | 10 | 40,83% | 38,33% | 41,67% | 40,83% |
| person17 | 24 | 20 | 76,67% | 76,67% | 77,50% | 72,50% |
| person18 | 24 | 21 | 74,17% | 72,50% | 75,00% | 71,67% |
| person19 | 24 | 24 | 85,83% | 89,17% | 87,50% | 82,50% |
| person20 | 24 | 23 | 82,50% | 84,17% | 85,00% | 81,67% |
| person21 | 24 | 21 | 75,00% | 75,83% | 74,17% | 73,33% |
| person22 | 24 | 19 | 67,50% | 68,33% | 67,50% | 61,67% |
| person23 | 24 | 22 | 81,67% | 75,83% | 80,83% | 78,33% |
| person24 | 24 | 22 | 72,50% | 70,83% | 74,17% | 71,67% |
| person25 | 24 | 21 | 67,50% | 70,00% | 67,50% | 68,33% |

Người 14 (9/24 query được phục vụ ở ba kịch bản) và 16 (10/24) có độ phủ thấp nhất. `person22_handwaving_d2.mp4` chỉ có 7/174 cặp B hợp lệ (4,02%); vector điền 0 của clip đó không được hiểu thành chuyển động bằng 0. Từ chối query ít dữ liệu làm P@5 toàn bộ giảm, nhưng tránh xếp hạng bằng tín hiệu thiếu.

## Năm lượt chia người

| Lượt | Người làm query | Gallery | Query | Phục vụ Euclidean | Phục vụ Hellinger | P@5 Euclidean nhóm | P@5 cosine | P@5 Hellinger | P@5 Euclidean 324 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 01, 06, 11, 16, 21 | 479 | 120 | 95 | 95 | 68,17% | 68,17% | 68,50% | 67,50% |
| 1 | 02, 07, 12, 17, 22 | 479 | 120 | 101 | 101 | 71,50% | 73,00% | 71,17% | 68,33% |
| 2 | 03, 08, 13, 18, 23 | 480 | 119 | 106 | 106 | 73,28% | 71,60% | 73,28% | 70,59% |
| 3 | 04, 09, 14, 19, 24 | 479 | 120 | 92 | 90 | 63,33% | 62,67% | 62,67% | 64,33% |
| 4 | 05, 10, 15, 20, 25 | 479 | 120 | 106 | 106 | 72,33% | 73,50% | 72,50% | 71,17% |

## Kết quả trung gian và log

- summary.json (artifact cục bộ: `outputs/evaluation/similarity-scenarios/summary.json`): giao thức, SHA-256 của sáu JSONL, kết quả tổng/theo lượt/theo người/theo hành động, ma trận nhầm Top-1, nguyên nhân từ chối và khoảng bootstrap.
- fold_profiles.json (artifact cục bộ: `outputs/evaluation/similarity-scenarios/fold_profiles.json`): mean/std, số phép đo hợp lệ, các chiều hoạt động, số video dùng được của từng nhóm trong mỗi lượt và trung vị hiệu chỉnh Hellinger. Đây là 5 profile riêng, mỗi profile có đủ A–F.
- query_results.jsonl (artifact cục bộ: `outputs/evaluation/similarity-scenarios/query_results.jsonl`): 2.396 dòng = 599 query × 4 kịch bản. Mỗi dòng có quality của cả sáu nhóm, số ứng viên đủ điều kiện, Top-5, support, khoảng cách A–F, tỷ lệ chiều hợp lệ chung và hai khoảng cách thành phần của B trong kịch bản Hellinger.

Ví dụ `person01_handclapping_d1.mp4`: Euclidean theo nhóm xếp một clip handclapping của person02 đầu tiên, điểm tổng 0.571, support 1.00. Sáu khoảng cách thành phần: A 0.180; B 0.790; C 0.649; D 1.065; E 0.760; F 0.080. Điểm tổng tính theo trọng số đã nêu, và mỗi thành phần đều có trong log. Giá trị distance giữa các công thức khác nhau có thang khác nhau; so thứ hạng và metric khi đánh giá.

Cả sáu **nhóm vector** tham gia mọi kết quả được trả. Một số chiều riêng lẻ vẫn có thể thiếu và được loại theo validity mask; log ghi tỷ lệ chiều chung của từng nhóm. Nếu yêu cầu mọi vị trí trong đủ 324 chiều đều hợp lệ, cần một giao thức chặt hơn nữa và tỷ lệ phục vụ sẽ thấp hơn.

## Diễn giải

Khi bắt buộc đủ sáu nhóm, cosine và Euclidean theo nhóm gần nhau về P@5 tổng. Euclidean theo nhóm có mAP@5 cao nhất; cách ghép 324 chiều rồi đo Euclidean thấp hơn, phù hợp nhận xét số chiều của B/D có thể chi phối khi không cân bằng nhóm. Hellinger ở B không cho lợi ích rõ trong cấu hình hiện tại và đòi histogram đầy đủ hơn.

Giới hạn lớn nhất là độ phủ: 99/599 query không đủ cả sáu nhóm, trong đó 58 chỉ thiếu D. KTH gồm 599 clip ngắn, sáu hành động, camera tương đối tĩnh; kết quả không chứng minh hiệu quả trên video tự nhiên hoặc truy vấn ngoài sáu lớp. Trọng số, ngưỡng và hiệu chỉnh Hellinger chưa được tối ưu trên tập phát triển độc lập.

Chạy lại từ thư mục gốc:

```powershell
python scripts/evaluate_similarity_scenarios.py
python scripts/render_similarity_report.py
python -m unittest discover -s tests -p test_similarity_scenarios.py -v
```

Sáu kiểm thử cho mask B/D, Euclidean/cosine, chiều thiếu, fit trên gallery và bắt buộc sáu nhóm đều đạt. Script còn tự kiểm tra đủ 599 video, 25 người, sáu hành động, đủ 2.396 kết quả, không rò người query vào Top-5 và mọi hit có sáu khoảng cách thành phần. Các file dưới `outputs/` bị Git bỏ qua; cần lưu chúng cùng báo cáo để truy vết chi tiết.
