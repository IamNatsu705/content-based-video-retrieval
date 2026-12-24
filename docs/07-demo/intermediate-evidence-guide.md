# Log và ảnh trung gian dùng cho báo cáo

## 1. Kết luận kiểm tra

Mã trích rút A–F hiện đều ghi log theo các đại lượng chất lượng đang dùng, nhưng không nên
dùng ngày tạo file làm bằng chứng duy nhất. Riêng bộ ảnh/log A cũ được tạo trước lần sửa cuối
của `feature_a.py`, nên chưa chứng minh chắc chắn rằng ảnh thuộc đúng phiên bản mã nguồn.

Giải pháp là tạo một **bộ minh chứng có truy vết** sau mỗi lần đổi tiền xử lý hoặc công thức
A–F. Bộ này không thay thế kết quả trích toàn bộ 599 video; nó phục vụ giải thích và báo cáo.

## 2. Tạo lại bộ minh chứng

```powershell
.\.venv\Scripts\python.exe scripts/generate_intermediate_evidence.py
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
.\.venv\Scripts\python.exe scripts/smoke_test_runtime.py --base-url http://127.0.0.1:8000 --output outputs/evaluation/report-evidence-current
```

Lệnh này cần API tại `http://127.0.0.1:8000` và PostgreSQL đang chạy.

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

## 6. Chạy riêng từng module để debug

Các bước dưới đây chỉ đọc video và ghi sản phẩm vào `outputs/debug/`; không cần
khởi động API hay PostgreSQL. Chạy từ thư mục gốc dự án bằng Python của `.venv`.
Mỗi lệnh PowerShell bên dưới nằm trên một dòng để có thể copy và chạy ngay. Đường dẫn
đầu vào phải là file video đầy đủ đuôi `.mp4`; không thêm dấu `\` ở cuối lệnh.

| Module | Hàm chính | Đầu ra cần quan sát |
| --- | --- | --- |
| Đọc video kho | `video_reader.load_gray_video` | `GrayVideo`: frame xám `(T,H,W)`, FPS; reader kho kiểm tra 25 FPS |
| Thích nghi MP4 mới | `query_video.load_query_video` | Frame xám lấy mẫu 25 Hz, giữ tỷ lệ và toàn thời lượng; metadata trước/sau |
| Ước lượng vùng người | `person_region.estimate_person_regions` | `masks (T,H,W)`, `boxes (T,4)` theo `(x,y,w,h)`, `valid (T,)` |
| Chuyển động ảnh | `motion_flow.calculate_dense_flow` | Flow `(H,W,2)` cho một cặp frame; hai thành phần dịch chuyển theo ảnh |
| Trích đặc trưng | `feature_a` đến `feature_f` | Vector A16/B120/C24/D84/E48/F32, quality và diagnostics riêng từng nhóm |
| Điều phối A–F | `combined.extract_all` hoặc `extract_query_from_path` | Sáu vector, validity mask, tên từng chiều, quality và thông tin input |

Các script nhóm A–F là điểm chạy độc lập. Chúng vẫn gọi những bước tiền xử lý
cần thiết bên trong; không phải bỏ qua các phụ thuộc đầu vào của nhóm. Chạy trực
tiếp file định nghĩa như `src/cbvr/features/feature_e.py` không tự trích video.

### Chạy riêng nhóm E và xem ảnh

```powershell
$env:PYTHONPATH = 'src'; .\.venv\Scripts\python.exe scripts/extract_feature_e.py data/raw/boxing/person01_boxing_d1.mp4 --output outputs/debug/feature-e/record.jsonl --log-file outputs/debug/feature-e/extraction.log --visualization-dir outputs/debug/feature-e/images --max-visualizations 1
```

Mở `record.jsonl` để xem 48 giá trị, `named_values` và `quality`; mở PNG dưới
`images/boxing/` để xem vùng người, ảnh chuẩn hóa 32×32 và histogram mức xám.
Đổi tên script và thư mục `feature-e` thành `feature-a` … `feature-f` để chạy nhóm khác.
Các lệnh này ghi đè output được chỉ định khi chạy lại.

CLI từng nhóm dùng reader kho **25 FPS**. Với MP4 mới cần thích nghi FPS/kích thước,
dùng luồng query tổng hợp:

```powershell
$env:PYTHONPATH = 'src'; .\.venv\Scripts\python.exe scripts/extract_features.py data/raw/boxing/person01_boxing_d1.mp4 --output outputs/debug/combined.json
```

JSON tổng hợp có `groups.a` … `groups.f`, mỗi nhóm gồm `vector`, `valid`,
`named_values` và `quality`. Có thể thay đường dẫn trên bằng MP4 mới.

### Gọi riêng các bước tiền xử lý

Để xem chuyển động xuyên suốt clip, xuất video bằng CLI sau (không cần API/DB):

```powershell
.\.venv\Scripts\python.exe scripts/visualize_preprocessing.py data/raw/handwaving/person13_handwaving_d3.mp4 --stage all --output-dir outputs/debug/preprocessing-handwaving
```

Thay `--stage all` bằng `gray`, `regions` hoặc `flow` để chạy riêng bước cần xem.
`regions` cần đọc ảnh xám rồi ước lượng vùng người; `flow` chỉ cần ảnh xám và tính
Farneback, không trích A–F. Với video mới, thêm `--input-mode query` để dùng đúng
bước thích nghi 25 Hz/kích thước của upload. Mặc định `catalog` yêu cầu 25 FPS.

Đầu ra gồm `gray.mp4`, `mask.mp4`, `regions.mp4`, `flow.mp4` theo bước đã chọn,
PNG lấy sáu mốc minh họa cho mỗi video, `regions.npz` chứa mask/box/valid khi chạy
`regions`, và `summary-<stage>.json`. Các file cùng tên được ghi đè khi chạy lại;
dùng thư mục output riêng cho từng video hoặc phiên bản muốn đối chiếu.

Flow có hai nửa: trái là mũi tên flow thô phóng đại 4 lần, phải là hướng bằng màu
và độ lớn bằng độ sáng. Thang độ lớn cố định mặc định bão hòa ở 5 pixel/cặp, có thể
đổi bằng `--flow-display-limit`; đây chỉ là cấu hình hiển thị. Flow chưa trừ chuyển
động thân/nền như các phép đo trong đặc trưng. Video flow có `T-1` frame cho `T`
frame nguồn; các video còn lại có `T` frame. MP4 là ảnh minh họa nén; dùng NPZ để
kiểm tra chính xác mask. Padding về kích thước chẵn chỉ áp dụng khi ghi video.

Trong Python, sau khi đặt `PYTHONPATH=src`, có thể gọi từng hàm mà không chạy tìm kiếm:

```python
from cbvr.preprocessing.query_video import load_query_video
from cbvr.preprocessing.person_region import estimate_person_regions
from cbvr.preprocessing.motion_flow import FarnebackConfig, calculate_dense_flow

video = load_query_video("data/raw/boxing/person01_boxing_d1.mp4")
print(video.frames.shape, video.frames.dtype, video.fps)

regions = estimate_person_regions(video.frames)
print(regions.masks.shape, regions.boxes.shape, regions.valid.sum())

flow = calculate_dense_flow(video.frames[0], video.frames[1], FarnebackConfig())
print(flow.shape, flow.dtype)
```

Flow ở đây là dịch chuyển ảnh thô, đơn vị pixel/frame đã lấy mẫu. Các nhóm chuyển
động còn dùng ước lượng thân/nền và chuẩn hóa riêng; flow không phải vận tốc vật lý.

### Chạy cả sáu nhóm trên hai ca

```powershell
.\.venv\Scripts\python.exe scripts/generate_intermediate_evidence.py --output outputs/debug/video-modules/features
```

Lệnh này chạy sáu CLI riêng cho mỗi ca, tạo 12 PNG cùng JSONL/log và manifest.
`validity` của một chiều và điều kiện đủ chất lượng của cả nhóm là hai việc khác
nhau: một nhóm có thể tính được nhiều giá trị nhưng vẫn thiếu quan sát để tìm kiếm.

### Kết quả chạy debug ngày 19/12/2026

Bộ đã chạy được lưu cục bộ tại `outputs/debug/video-modules-20261219/`:

- `preprocessing/summary.json`: kích thước và thống kê đầu ra từng bước;
- `preprocessing/01-gray.png`, `02-regions.png`, `03-flow.png`: ảnh kiểm tra;
- `preprocessing/arrays.npz`: frame xám, mask, box, cờ hợp lệ và flow của cặp frame 57–58;
- `combined.json`: sáu vector/mask/quality qua CLI tổng hợp;
- `features/success/` và `features/low-coverage/`: kết quả sáu CLI độc lập trên hai ca;
- `verification.json`: đối chiếu từng vector và validity mask giữa CLI riêng và tổng hợp.

Ca bình thường có 115 frame xám `(115,120,160)`, 25 FPS; vùng người hợp lệ 115/115
frame, box `(115,4)` và flow một cặp `(120,160,2)`. Sáu vector và validity mask
từ CLI riêng **khớp từng phần tử** với CLI tổng hợp trên video này. Nhóm D có
71/84 chiều hợp lệ; các nhóm còn lại đủ chiều hợp lệ. Ca thiếu dữ liệu có 14
quan sát hợp lệ mỗi nhóm, tỷ lệ khoảng 11%, không đạt ngưỡng tìm kiếm.

### Dừng từng dòng trong debugger

Trong VS Code/Cursor, cấu hình local `.vscode/launch.json` có mục
`Debug person_region: mask and boxes` để chạy CLI trực quan với `--stage regions`.
File cấu hình IDE này bị Git bỏ qua. Đặt breakpoint trong
`src/cbvr/preprocessing/person_region.py` ở dòng
`points = cv2.findNonZero(person.astype(np.uint8))`, rồi chọn cấu hình và nhấn F5.
Tại đây `frame`, `seed`, `appearance`, `candidate`, `person` đã được tính cho
frame hiện tại; `person` còn chưa qua kiểm tra kích thước/hộp bao. Có thể đặt
điều kiện breakpoint `index == 57` để chỉ dừng ở frame 57 (chỉ số từ 0).

Khi đang dừng đúng dòng đó, chọn stack frame `estimate_person_regions`, rồi
chạy lần lượt trong **Debug Console** để xem ảnh xám, hạt chuyển động, mask
ngoại hình và mask người ứng viên từ trái sang phải:

```python
preview = np.hstack([frame, seed.astype(np.uint8) * 255, appearance.astype(np.uint8) * 255, person.astype(np.uint8) * 255])
cv2.imshow("gray | seed | appearance | person", cv2.resize(preview, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST))
cv2.waitKey(0)
cv2.destroyAllWindows()
```

`waitKey(0)` đợi nhấn phím khi cửa sổ ảnh đang được chọn; làm bước này trước khi
tiếp tục F10/F5. Cách xem cửa sổ yêu cầu OpenCV có GUI (bản Windows hiện tại có
WIN32UI). Nếu muốn xem ngay bằng tab ảnh trong IDE, thay các lệnh cửa sổ bằng:

```python
cv2.imwrite("outputs/debug/person-region-debug/current-frame.png", preview)
```

Thư mục output được CLI tạo trước khi vào hàm tách người. Sau khi F5 chạy hết,
`mask.mp4`, `regions.mp4`, PNG và `regions.npz` chứa output cuối cùng, với hộp bao
đã làm mượt theo thời gian. Nhấn F11 để vào hàm con và F10 để đi qua từng dòng.

Để debug E bằng debugger có sẵn của Python, thêm `-m pdb` trước tên script:

```powershell
$env:PYTHONPATH = 'src'; .\.venv\Scripts\python.exe -m pdb scripts/extract_feature_e.py data/raw/boxing/person01_boxing_d1.mp4 --output outputs/debug/feature-e-pdb/record.jsonl
```

Dùng `n` để sang dòng, `s` để đi vào hàm, `p ten_bien` để xem giá trị, `c` để chạy
tiếp và `q` để thoát. Trong IDE, chạy/debug script wrapper với cùng tham số và
đặt breakpoint tại `load_query_video`, `estimate_person_regions`,
`calculate_dense_flow` hoặc `extract_feature_e`, tùy luồng đang kiểm tra.
