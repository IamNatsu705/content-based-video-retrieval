# Chiến thuật trích xuất và lưu kết quả

> **Thiết kế checkpoint/resume, không phải hướng dẫn chạy hiện hành.** Trích query
> tích hợp đã có trong `features/combined.py`; cơ chế checkpoint theo hash và batch
> resume dưới đây chưa triển khai đầy đủ. Đề xuất hai bảng bên dưới là lịch sử,
> đã được thay bằng [schema snapshot bảy bảng](../04-database/database-design.md).

## Quyết định thiết kế

Một video được đọc một lần, tách vùng người một lần, tính flow tối đa một lần cho
mỗi cặp cần dùng. Sáu bộ tổng hợp nhận lại các quan sát dùng chung và xuất sáu
vector riêng. Mỗi video có một file kết quả để chạy tiếp khi gián đoạn; sau đó nhập
vào PostgreSQL. Phương án hai bảng ban đầu đã được thay bằng schema snapshot.

Đây là thiết kế cho batch có checkpoint, chưa phải batch đã chạy. Các module A–F
đã chạy độc lập và query tích hợp đã có. Công thức và tài liệu nguồn 00–02 giữ nguyên.

## Vì sao chọn phương án này

Hiện A/B/C tự tính mặt nạ và flow, D gọi lại B, E/F cũng tự tách vùng người.
Chạy sáu script riêng vì vậy lặp lại tiền xử lý. Tối ưu trọng tâm là chia sẻ phép
tính đắt tiền; không thay công thức, không giảm số frame hoặc độ chính xác vector.

599 video đã có đủ sáu bản ghi. Tuy nhiên chỉ 105 video có toàn bộ cờ thống kê D hợp
lệ; B có 14 video thiếu thống kê ô và C có 7 video thiếu tương quan. Vì vậy
“chạy thành công” và “đủ quan sát” là hai khái niệm độc lập.

## Pipeline cho một video

```text
Video
  -> nhận diện nguồn + kiểm tra phiên bản kết quả đã có
  -> giải mã toàn bộ frame xám
  -> ước lượng mask và hộp người một lần
  -> duyệt frame/cặp theo thứ tự gốc
       ảnh + mask + hộp                     -> E
       absdiff tại cùng tọa độ + hộp        -> F
       dense flow + tham chiếu thân/nền     -> A
       relative flow + mask/hộp             -> B, C
       chuỗi cường độ ô của B               -> D
  -> tổng hợp A–F + trạng thái + mask hợp lệ
  -> kiểm tra kết quả và ghi file nguyên tử
  -> nhập CSDL ở bước riêng
```

### Các kết quả dùng chung

| Dữ liệu | Tính khi nào | Nơi dùng |
| --- | --- | --- |
| Frame xám | Một lần/video | A–F |
| Mặt nạ và hộp người | Một lần/video | A–F |
| Dense flow | Một lần/cặp cần flow | A, B, C; D dùng gián tiếp |
| Flow tham chiếu thân | Một lần/cặp đủ điều kiện | A, B, C |
| Flow tham chiếu nền | Khi tính A | A |
| Relative flow | Khi có tham chiếu thân | B, C |
| Chuỗi cường độ/validity từng ô B | Tích lũy theo thời gian gốc | B, D |
| Sai khác ảnh | Một lần/cặp F cần dùng | F |

Không dùng một cờ hợp lệ chung cho cả **sáu nhóm**: E hợp lệ theo frame và F có điều
kiện riêng, không phụ thuộc flow. Tuy nhiên nguồn mô tả một tập `G` dùng chung cho
các nhóm cần phép đo flow tham chiếu. Các module hiện tại đang nới điều kiện theo
nhóm và D còn giữ validity riêng từng hàng; đây là
[sai khác triển khai đã biết](implementation-conformance-notes.md),
không phải quy tắc mới thay thế phần 02. Pipeline tích hợp phải chốt phiên bản
semantics trước khi tái sử dụng output. Mọi chiều vẫn chỉ nhận giá trị từ ảnh hoặc
phép đo suy ra từ ảnh.

### Bộ nhớ và cách chạy

- Với clip KTH hiện tại, giữ frame và mask của một video trong RAM như code đang có.
- Tính flow theo từng cặp, tích lũy số liệu cần thiết rồi giải phóng flow; không giữ
  cả chuỗi dense flow trong RAM hoặc ghi xuống ổ đĩa mặc định.
- Giữ các chuỗi số nhỏ cần cho phân vị A, tương quan C, đoạn liên tục và detrend D.
- Hình chẩn đoán chỉ tạo khi được yêu cầu, trên vài frame/cặp đại diện.
- Bắt đầu với một worker; cho phép 2–4 worker theo video nếu RAM phù hợp. Không
  chạy song song sáu nhóm của cùng video. Mỗi worker đặt OpenCV một thread như CLI
  hiện tại để hạn chế lồng nhiều tầng song song.
- Chỉ một lượt chạy ghi vào cùng thư mục kết quả; chưa cần hàng đợi hay scheduler.

Lợi ích thời gian là kỳ vọng từ giảm phép tính lặp, chưa có benchmark pipeline chung.
Video dài hơn phạm vi clip KTH sẽ cần thiết kế đọc theo cửa sổ sau này.

## Định dạng đầu ra tối thiểu

Một file JSON cho mỗi cặp `(source_sha256, extractor_version)`:

```text
outputs/extracted-features/unified/<extractor_version>/<source_sha256>.json
```

Một bản ghi chứa:

| Trường | Ý nghĩa |
| --- | --- |
| `source_sha256` | Hash byte video để nhận diện nguồn và tránh xử lý trùng |
| `source_path` | Vị trí mở video; dùng quản trị |
| `extractor_version` | Phiên bản toàn bộ công thức, tham số và tiền xử lý |
| `execution_status` | `succeeded`, `partial` hoặc `failed` |
| `vectors` | Sáu trường A–F; mỗi trường là mảng đúng chiều hoặc null |
| `quality` | Kết quả thực thi và validity/coverage/error riêng từng nhóm |
| `elapsed_seconds` | Thời gian chạy |

`quality` của mỗi nhóm gồm `execution_status`, `valid_mask` dài đúng số chiều,
`measurements` giữ quality hiện có và `error` nếu có lỗi. Mask dùng boolean cho
dễ đọc và kiểm tra. Tên/thứ tự chiều dùng
[schema đã công bố trong phần 03](implementation-conformance-notes.md)
và định nghĩa trong mã theo phiên bản, không
lưu thêm một bản sao `named_values` trong mỗi kết quả tích hợp. CLI riêng A–F hiện
có vẫn hữu ích cho debug.

Hash chỉ nhận diện nguồn/cache, không tham gia vector hoặc điểm tương đồng. Hash
byte không phát hiện được hai bản mã hóa khác nhau của cùng nội dung. File nguồn
phải ổn định trong khi đọc/hash/trích; nếu thay đổi thì loại lần chạy và đọc lại.

## Thiếu dữ liệu và lỗi

| Tình huống | Vector lưu | Trạng thái thực thi | Chạy lại tự động khi resume? |
| --- | --- | --- | --- |
| Đo thành công, mọi chiều hợp lệ | Vector | `succeeded` | Không |
| Đo thành công, một số chiều thiếu | Vector với 0 điền thiếu + mask | `succeeded` | Không |
| Chạy được nhưng không có chiều hợp lệ | null, mask toàn false | `succeeded` | Không |
| Nhóm gặp exception | null, mask toàn false + lỗi | `failed` | Theo yêu cầu retry |

Trạng thái toàn video là `succeeded` nếu cả sáu nhóm chạy xong, `partial` nếu chỉ
một số nhóm chạy được và `failed` nếu không nhóm nào chạy được. Không dùng trạng
thái này để khẳng định video đủ tốt cho tìm kiếm; phải đọc mask và số quan sát.

Số 0 hợp lệ vẫn giữ nguyên. Không suy mask bằng phép kiểm tra `value != 0`. Ví dụ
bin histogram B bằng 0 có thể hợp lệ; ô không có quan sát là thiếu. Cần một adapter
riêng từng nhóm để ánh xạ quality hiện có sang mask theo thứ tự chiều. Với D, một
cờ peak điều khiển hai chiều; với E/F, cờ thống kê điều khiển cả mean/std tương ứng.

Lỗi flow không hủy kết quả E/F có thể tính được. Lỗi B có thể làm D thất bại phụ
thuộc; ghi rõ nguyên nhân. Giữ logic trung tâm nhỏ, không xây framework plugin.

## Chạy tiếp và thử lại

1. Nếu file cùng hash/phiên bản tồn tại, đọc và kiểm tra schema, kích thước và mask.
2. Nếu lần trước cả sáu nhóm đã chạy xong, bỏ qua, kể cả khi có phép đo thiếu.
3. Nếu file chưa có, hỏng hoặc được yêu cầu thử lại, chạy toàn video. Đây là lựa
   chọn đơn giản vì tiền xử lý chung đã rẻ hơn sáu lượt riêng.
4. Khi thử lại cùng phiên bản, giữ kết quả nhóm đã thành công nếu lần mới nhóm đó
   bị lỗi; cập nhật nhóm được phục hồi. Không ghi đè một kết quả tốt bằng lỗi mới.
5. Ghi kết quả ra file tạm trong cùng thư mục, đóng file rồi thay thế nguyên tử.
   Chỉ file cuối có schema hợp lệ mới được coi là checkpoint hoàn chỉnh.

Không retry chỉ vì thiếu lag, không có đỉnh hoặc ít frame thấy người. Thử lại có
ích khi khắc phục được lỗi I/O, nguồn, môi trường hoặc thay thuật toán. Thay thuật
toán/tham số phải tăng phiên bản và tạo kết quả riêng. Log ghi từng lần thử; không
cần bảng lịch sử job ở giai đoạn này.

## Dữ liệu cũ và phiên bản

Không cần trích lại ngay 599 video chỉ để đổi hình thức lưu. Tạo bộ nhập đọc sáu
JSONL hiện có, ghép theo đường dẫn nguồn chuẩn hóa (khóa quản trị, không phải tín
hiệu nội dung), kiểm tra tính duy nhất và kích thước rồi chuyển thành record tích
hợp. Tính hash của file nguồn còn trên đĩa để định danh.

JSONL cũ không lưu hash tại lúc trích, nên hash tính hôm nay không chứng minh video
chưa từng đổi. Gắn phiên bản `legacy-snapshot-v1`, lưu nguồn JSONL trong provenance
và ghi rõ `source_verified_at_extraction=false`. Không tuyên bố các kết quả cũ đã
được tạo bởi pipeline chung. Muốn có provenance được xác nhận phải chạy trích lại.

Mỗi phiên bản mới phải có mô tả cấu hình cố định và mã nguồn tương ứng. Khi đổi
chuẩn hóa tìm kiếm nhưng công thức trích không đổi thì chỉ đổi search profile,
không tăng extractor version và không trích lại.

## Thứ tự triển khai và nghiệm thu

1. Chuẩn hóa record tích hợp và adapter mask; nhập thử JSONL cũ, kiểm tra 599 khóa
   chung và các trường hợp thiếu đã biết.
2. Bổ sung entry point trích tất cả nhóm với tiền xử lý dùng chung, tái sử dụng các
   hàm tổng hợp hiện có.
3. So sánh vector/quality pipeline chung với pipeline riêng trên clip đại diện và
   ca thiếu dữ liệu. Mask/count phải trùng; sai số vector phải trong dung sai số học
   được công bố, không được che thay đổi công thức bằng dung sai lớn.
4. Thử gián đoạn, resume, file lỗi, lỗi flow, rename video và retry không mất kết quả.
5. Viết migration hai bảng và importer riêng khi bắt đầu giai đoạn CSDL; nhập lại
   phải không tăng số bản ghi. Đây chưa phải thao tác đã thực hiện.
6. Benchmark full dataset: thời gian, RAM đỉnh, số file hợp lệ và số lỗi. Giữ các
   hình/log chi tiết ở chế độ chẩn đoán.

Kết quả dưới `outputs/` đang bị Git bỏ qua. Chúng cần được sao lưu cùng video và
cấu hình phiên bản; Git chỉ giữ mã nguồn/tài liệu, không thay thế bản sao dữ liệu.
