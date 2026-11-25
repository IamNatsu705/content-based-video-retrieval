# Đối chiếu đặc tả và trạng thái triển khai trích rút

> Các đường dẫn `outputs/...` là artifact cục bộ, không được đưa lên GitHub.
> Nhận gói minh chứng của nhóm hoặc tái tạo theo [hướng dẫn log/ảnh](../07-demo/intermediate-evidence-guide.md).

## Mục đích và phạm vi

Tài liệu này giải thích **cách triển khai hiện tại liên hệ với đặc tả nguồn**, không
thay thế hoặc sửa nội dung trong `docs/00-source-documents`, `docs/01-dataset` hay
`docs/02-features`. Khi có khác biệt, đặc tả nguồn vẫn là mốc đối chiếu; phần 03 có
trách nhiệm mô tả trung thực code đang làm gì, tác động của lựa chọn đó và phạm vi
phải trích lại nếu thay đổi.

Ba trạng thái được dùng:

- **Khớp:** code thực hiện đúng đại lượng và điều kiện đã mô tả.
- **Quy ước triển khai:** nguồn không khóa chi tiết này; phần 03 chọn một quy ước
  xác định để vector có schema ổn định.
- **Sai khác đã biết:** code hiện tại khác cách diễn đạt trong nguồn; kết quả vẫn
  được giữ để đánh giá nhưng không được gọi là khớp tuyệt đối.

## Bảng trạng thái chính

| Nội dung | Code hiện tại | Trạng thái | Tác động |
| --- | --- | --- | --- |
| A: tâm dùng cho chiều 10–11 | Tâm hộp bao | Sai khác đã biết | Hai chiều A có thể dao động khi hộp/mask bị cắt hoặc đổi kích thước |
| B: ô không có pixel người trong cặp hợp lệ | Loại khỏi mean/std của ô | Sai khác đã biết | Mean có thể cao hơn cách coi giá trị ô là 0; validity khác theo ô |
| D: đoạn liên tục | Tìm riêng cho từng hàng từ validity B | Sai khác đã biết | Sáu hàng có thể dùng sáu khoảng thời gian khác nhau; coverage D bảo thủ hơn |
| E của dự án | Tính trên đủ các frame có mask hợp lệ | Khớp | Không phụ thuộc optical flow và không tự bỏ frame cuối |
| E trong source bên ngoài đã thử | Chỉ có `T-1` vị trí và bị gate bởi `good` của flow | Không áp dụng vào dự án | Bỏ frame cuối và loại cả frame có mask tốt khi flow không hợp lệ |
| Thuật toán mask/hộp hiện tại | Heuristic chuyển động và ngoại hình | Quy ước triển khai | Hợp lệ về nguồn dữ liệu, nhưng có ca mất người ở đầu/cuối clip |
| PP-HumanSeg bên ngoài | Semantic mask kèm tracking crop | Phương án thử nghiệm, chưa áp dụng | Tốt với động tác tại chỗ nhưng từng cắt thân/chân ở locomotion |
| Thứ tự nội bộ B/D/E/F | Theo các bảng tên trường trong phần 03 và mã nguồn | Quy ước triển khai | Phải reorder source ngoài trước khi so sánh hoặc nhập chung |

## A: tâm hộp và tâm vùng tham chiếu

Đặc tả nguồn dùng tâm của vùng tham chiếu chuyển động cho dịch chuyển chuẩn hóa.
Triển khai hiện tại dùng tâm hình học của hộp bao tại hai frame liên tiếp và đặt tên
hai chiều là `bbox_center_displacement_mean_x/y_all_pairs`.

Hai cách gần nhau khi mask đầy đủ và hộp ổn định. Chúng khác rõ khi người ở sát mép,
hộp bị cắt chân/tay hoặc kích thước hộp thay đổi vì nhiễu. Sai khác chỉ trực tiếp tác
động chiều 10–11 của A, nhưng có thể ảnh hưởng các lớp di chuyển ngang ảnh.

Nếu sửa theo nguồn, pipeline phải chuyển tâm vùng giữa người từ bước ước lượng
$g_t$ sang A, chỉ tạo displacement khi điều kiện hợp lệ tương ứng được thỏa. Khi đó:

- đổi tên hai trường để không tiếp tục gọi là `bbox_center`;
- tăng phiên bản extractor A;
- trích lại A, cập nhật validity và đánh giá A/kết hợp trước–sau;
- không cần trích lại B–F nếu mask, flow và các nhóm đó không đổi.

## B và D: số 0 hợp lệ, ô thiếu và tập hợp `G`

Trong công thức nguồn, năng lượng ô có mẫu số `max(|P|,1)`. Với một cặp thuộc tập
hợp lệ chung nhưng ô không có pixel người, công thức cho giá trị 0. Code hiện tại
chỉ coi ô là quan sát khi ô chứa ít nhất một pixel mặt nạ; ô rỗng được điền 0 nhưng
đánh dấu thiếu và bị loại khỏi mean/std.

Đây không chỉ là khác biệt cờ chất lượng. Việc loại các thời điểm 0 có thể làm mean
cường độ B tăng và làm mỗi ô có một trục validity khác nhau. D kế thừa các cờ đó,
chỉ coi một hàng hợp lệ khi cả hai ô trái/phải có quan sát, rồi tìm đoạn liên tục dài
nhất riêng cho từng hàng. Vì vậy sáu chuỗi D có thể được detrend và tính lag trên
sáu khoảng thời gian khác nhau.

Cách hiện tại bảo thủ trước mask thiếu: nó không tự kết luận “không thấy pixel” là
“không chuyển động”. Đổi lại, nó không khớp chữ nghĩa của tập `G` chung trong nguồn.
Không được dùng coverage cao/thấp riêng để kết luận một cách tốt hơn; phải so retrieval
và xem hình mask.

Nếu chọn khớp nguồn trong phiên bản sau:

1. Xây dựng một `pair_valid/G` chung cho các phép đo cần flow tham chiếu.
2. Với `t` thuộc `G`, giữ năng lượng ô rỗng bằng 0 theo công thức, đồng thời lưu
   `cell_support_count=0` ngoài vector để không mất thông tin chất lượng.
3. D dùng cùng một đoạn `G` liên tục dài nhất cho sáu hàng.
4. Cập nhật unit test cho cả “0 hợp lệ” và “cặp không thuộc G”.
5. Tăng phiên bản, trích lại ít nhất B và D; audit A/C vì chúng cùng dùng điều kiện
   flow tham chiếu.

Nếu tiếp tục giữ cách bảo thủ hiện tại, các báo cáo phải gọi đây là **sai khác triển
khai có chủ đích**, không tuyên bố B/D khớp tuyệt đối với nguồn.

## E: theo frame, không theo cặp flow

Triển khai E của dự án đã tách đúng khỏi optical flow: E duyệt đủ $T$ frame, dùng
frame khi mask/hộp hợp lệ và mặt nạ sau chuẩn hóa không rỗng. Vì vậy phần này không
cần sửa chỉ vì source bên ngoài dùng `T-1` vị trí.

Nếu sau này tái sử dụng source bên ngoài, phải sửa nó để tạo mask cho cả frame cuối
và tổng hợp E bằng `frame_valid`, không bằng `good` của flow. Thay đổi đó yêu cầu
trích lại E của pipeline bên ngoài; nó không làm output E hiện tại mất hiệu lực.

## Mask/hộp và PP-HumanSeg

Báo cáo nguồn không khóa thuật toán phân đoạn, nên heuristic hiện tại và
PP-HumanSeg đều là lựa chọn triển khai hợp lệ nếu chỉ nhận pixel video. Sai khác ở
đây là chất lượng thực nghiệm, không phải tự động là sai công thức.

Benchmark cùng 120 video cho thấy PP-HumanSeg bên ngoài mạnh ở boxing/handclapping/
handwaving nhưng giảm mạnh ở jogging/running. Preview cho thấy tracking crop đôi khi
chỉ giữ thân trên hoặc bỏ chân khi người di chuyển qua ảnh. Do mask/hộp đi vào A–F,
nếu thay thuật toán hoặc sửa crop thì phải tăng phiên bản và trích lại **toàn bộ sáu
nhóm**, không thể chỉ thay ảnh minh họa trong báo cáo.

Kết quả chi tiết nằm tại
outputs/evaluation/external-vs-current/report.md (artifact cục bộ: `outputs/evaluation/external-vs-current/report.md`).

## Schema và thứ tự flatten chuẩn của dự án

Nguồn cố định thứ tự nhóm `A || B || C || D || E || F` và số chiều, nhưng không
khóa đầy đủ thứ tự nội bộ của mọi khối mean/std/segment. Phần 03 chọn schema dưới
đây làm hợp đồng triển khai hiện tại:

| Nhóm | Thứ tự nội bộ |
| --- | --- |
| A | Theo bảng 16 tên trường trong tài liệu A |
| B | 96 histogram row-major; sau đó 12 ô row-major, mỗi ô `[mean, std]` |
| C | Sáu hàng, mỗi hàng `[balance, correlation, inward, outward]` |
| D | 48 lag theo hàng; 12 peak theo hàng; 24 đoạn theo `segment` rồi `row` |
| E | Tám band `[mean,std]`; tám ô `[mean,std]`; 16 mean histogram |
| F | 16 ô row-major, mỗi ô `[mean,std]` |

Thứ tự là schema, không làm thay đổi ý nghĩa toán học. Một pipeline dùng permutation
khác vẫn có thể chuyển đổi mà không tính lại pixel nếu còn đủ tên trường và validity
mask. Adapter phải reorder **đồng thời vector, tên trường và mask hợp lệ**. Không được
trộn hai schema trong CSDL rồi giả định cùng index.

Pipeline tích hợp phải lưu `extractor_version` và một định danh schema. Sáu nhóm là
định dạng lưu gốc; vector 324 chiều chỉ được tạo như một view có thứ tự xác định.

## Cách trình bày trong các phần báo cáo sau

- **Phần 03:** mô tả code, tham số, schema, validity, sai khác đã biết và phạm vi
  phải trích lại. Tài liệu này là đầu mối đối chiếu.
- **Phần 04:** lưu version/schema bên cạnh vector, không trộn output khác version.
- **Phần 05:** chỉ so sánh vector tương thích schema và dùng validity đúng index.
- **Phần 06:** báo cáo số liệu trước–sau khi sửa; nhãn chỉ dùng sau extraction.

Một thay đổi câu chữ trong báo cáo không làm output cũ trở thành output mới. Mọi
thay đổi đại lượng đo, validity hoặc mask/hộp phải có phiên bản mới, trích lại đúng
nhóm bị ảnh hưởng và đánh giá lại trước khi tuyên bố cải thiện.
