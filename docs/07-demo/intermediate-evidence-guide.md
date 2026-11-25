# Log và ảnh trung gian dùng cho báo cáo

## 1. Kết luận kiểm tra

Mã trích rút A–F hiện đều ghi log theo các đại lượng chất lượng đang dùng, nhưng không nên
dùng ngày tạo file làm bằng chứng duy nhất. Riêng bộ ảnh/log A cũ được tạo trước lần sửa cuối
của `feature_a.py`, nên chưa chứng minh chắc chắn rằng ảnh thuộc đúng phiên bản mã nguồn.

Giải pháp là tạo một **bộ minh chứng có truy vết** sau mỗi lần đổi tiền xử lý hoặc công thức
A–F. Bộ này không thay thế kết quả trích toàn bộ 599 video; nó phục vụ giải thích và báo cáo.

## 2. Tạo lại bộ minh chứng

```powershell
$env:PYTHONPATH = "src"
python scripts/generate_intermediate_evidence.py
```

Kết quả nằm tại `outputs/intermediate-results/report-pack-current/`:

- `manifest.json`: thời điểm tạo, các bước, kích thước A16/B120/C24/D84/E48/F32,
  SHA-256 của code tiền xử lý, code A–F và lệnh CLI;
- `pipeline.log`: sáu bước theo thứ tự cùng số chiều, thời gian và quality của từng nhóm;
- `success/feature-a` đến `success/feature-f`: ca bình thường;
- `low-coverage/feature-a` đến `low-coverage/feature-f`: ca thiếu dữ liệu hợp lệ;
- mỗi thư mục nhóm có `extraction.log`, `record.jsonl` và một PNG chẩn đoán.

Hai ca được cố định để so sánh được giữa các phiên bản:

| Ca | Video | Mục đích |
|---|---|---|
| Bình thường | `person01_boxing_d1.mp4` | Quan sát đầy đủ quy trình và sáu nhóm đủ điều kiện truy vấn |
| Ít dữ liệu | `person16_boxing_d2.mp4` | Chứng minh hệ thống không biến dữ liệu thiếu thành số 0 quan sát được |

## 3. Các bước trung gian để trình bày

| Bước | Sản phẩm | Điều cần giải thích |
|---|---|---|
| 1. Đọc video | ảnh `gray` | MP4 được giải mã thành chuỗi frame xám; không dùng tên file hay nhãn |
| 2. Tách người | ảnh `mask`, `region` | mask và hộp người giới hạn vùng đo, giảm ảnh hưởng nền |
| 3. Đo chuyển động | ảnh `motion` | flow/độ thay đổi chỉ được tính khi quan sát hợp lệ |
| 4. Chuẩn hóa người | ảnh `person32` | vùng người 32×32 phục vụ nhóm E, không làm nét riêng từng query |
| 5. Đo thay đổi | ảnh `difference` | pixel thay đổi và lưới quanh người phục vụ nhóm F |
| 6. Tổng hợp A–F | PNG từng nhóm và `record.jsonl` | trung bình, độ lệch chuẩn, tương quan hoặc nhịp tùy nhóm |
| 7. Kiểm tra chất lượng | `quality` và validity | dữ liệu thiếu bị đánh dấu không hợp lệ, không giả làm giá trị 0 |
| 8. So sánh với CSDL | `matches_stored_features` | trích lại bằng code hiện tại phải khớp vector/mask đã lưu |

Ảnh của sáu bước dùng chung và JSON đối chiếu CSDL được tạo lại bằng:

```powershell
python scripts/smoke_test_runtime.py --base-url http://127.0.0.1:8000 `
  --output outputs/evaluation/report-evidence-current
```

Bộ đã kiểm chứng hiện tại nằm tại `outputs/evaluation/report-evidence-current/`. Mỗi ca có
sáu mốc thời gian, mỗi mốc gồm
`gray`, `mask`, `region`, `motion`, `person32`, `difference`. `success.json` và
`low-coverage.json` chứa toàn bộ vector, validity, công thức và kết quả so sánh với CSDL.

## 4. Ý nghĩa ảnh riêng của từng nhóm

- **A**: hộp người, tâm và mũi tên dịch chuyển toàn thân.
- **B**: lưới 2×6 trên cơ thể và vector chuyển động trung bình từng ô.
- **C**: các cặp vùng đối xứng và tương quan phối hợp hai phía.
- **D**: chuỗi hoạt động theo hàng, đoạn liên tục dài nhất và đỉnh nhịp.
- **E**: vùng người chuẩn hóa và histogram mức xám trên pixel thuộc người.
- **F**: lưới 4×4, pixel đổi màu và heatmap trung bình/độ lệch chuẩn.

## 5. Quy tắc sau khi sửa thuật toán

Sau mỗi lần thay `video_reader.py`, `person_region.py`, `motion_flow.py` hoặc một nhóm A–F:

1. chạy lại `generate_intermediate_evidence.py`;
2. kiểm tra trực quan 12 PNG (sáu nhóm × hai ca);
3. chạy smoke runtime để so vector trích lại với PostgreSQL;
4. nếu không còn khớp, xây catalog mới có phiên bản thay vì ghi đè catalog cũ;
5. ghi kết quả đánh giá trước/sau; không chọn quy trình riêng cho một vài video.

`outputs/` bị Git bỏ qua vì các file này có thể tái sinh. Khi nộp báo cáo, sao chép đúng bộ
minh chứng đã dùng hoặc đóng gói kèm `manifest.json`; không chỉ chụp ảnh màn hình rời rạc.
