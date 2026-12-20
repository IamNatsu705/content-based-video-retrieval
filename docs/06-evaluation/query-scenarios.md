# Thử nghiệm MP4 mới, thời lượng và nội dung ngoài KTH

## Mục đích và phạm vi

Đối chiếu Yêu cầu 4 bằng đường upload thật: file mới có thời lượng khác nhau,
FPS khác 25, nội dung độc lập cùng chủ đề và nội dung ngoài sáu lớp KTH.
Không thay trọng số, ngưỡng chất lượng hoặc nhập query vào kho để cải thiện kết quả.
Nhãn kịch bản chỉ dùng khi đọc kết quả; mọi request gửi tên `query.mp4`.

Báo cáo chi tiết ở Mục 5.3 và 5.4.3 của
[báo cáo chương 4–5](../00-source-documents/bao-cao-phan-3-4.md).
[JSON kết quả có thể chia sẻ](../00-source-documents/report-assets/section-3-4/query-scenarios-results.json)
chứa SHA-256 của từng MP4, metadata trước/sau chuẩn hóa, Top-5 đầy đủ với support,
nhóm đủ dùng, số ứng viên và ba lần đo. Video và JSON chứa ảnh gốc ở `data/` và
`outputs/` bị Git bỏ qua; các ảnh minh họa nhỏ và JSON kết quả nằm cùng báo cáo.

## Nguồn dữ liệu

Nguồn ngoài KTH lấy từ [kho mẫu chính thức của OpenCV](https://github.com/opencv/opencv/tree/4.x/samples/data),
ngày 26/11/2026. OpenCV là nơi cung cấp mẫu; quyền đối với nội dung phim vẫn thuộc
chủ sở hữu tương ứng. Chỉ dùng đoạn mẫu cho kiểm thử và hình minh họa có ghi nguồn.
Không phân phối lại video trong Git. Nhánh `4.x` có thể thay đổi; script kiểm tra
mã SHA-256 sau đây và dừng nếu nguồn không khớp.

| Tệp nguồn | Thuộc tính đã giải mã | SHA-256 |
| --- | --- | --- |
| `vtest.avi` | 795 frame, 10 FPS, 768 × 576; cảnh nhiều người đi bộ | `45cddc9490be69345cbdab64ca583be65987e864ca408038e648db99e10516cf` |
| `Megamind.avi` | 270 frame, 23,976 FPS, 720 × 528; hoạt hình đối thoại tại bàn ăn | `0057387cb7e75c8fd1663b62cfdc51fa53f527795d0fe3c1fea2fd159d3130b5` |

Tải về đúng thư mục (không tải mỗi lần chạy benchmark):

```powershell
New-Item -ItemType Directory -Force data/queries/assignment/sources
Invoke-WebRequest 'https://raw.githubusercontent.com/opencv/opencv/4.x/samples/data/vtest.avi' -OutFile data/queries/assignment/sources/vtest.avi
Invoke-WebRequest 'https://raw.githubusercontent.com/opencv/opencv/4.x/samples/data/Megamind.avi' -OutFile data/queries/assignment/sources/Megamind.avi
```

Fixture KTH dùng `data/raw/boxing/person01_boxing_d1.mp4` (115 frame, 4,6 s):
bản sao byte, 10/30/50 frame đầu, nối năm lần và đổi 30 FPS giữ thời lượng.
Các fixture này **có cùng nguồn với kho**, không chứng minh tổng quát hóa.
Hai fixture walking dùng [10,12) và [10,30) giây của `vtest.avi`, giữ toàn khung.
Fixture ngoài miền dùng toàn bộ `Megamind.avi`. Script ghi MP4 `mp4v`, giữ FPS
nguồn cho hai video OpenCV; tái nén có thể làm thay đổi pixel và điểm.

## Tái lập

Giữ nguyên catalog 599 video đang phục vụ và chạy API mới ở một terminal:

```powershell
$env:PYTHONPATH = 'src'
python -m uvicorn cbvr.api.main:app --host 127.0.0.1 --port 8092
```

Ở terminal khác, không chạy đồng thời batch trích xuất hoặc test CPU:

```powershell
python -m pip install -r requirements-report.txt
python scripts/evaluate_query_scenarios.py --base-url http://127.0.0.1:8092 --repeats 3
python scripts/render_query_scenarios.py
```

Sau bước cài thư viện dựng hình, lệnh đánh giá tạo chín MP4 và `data/queries/assignment/manifest.json`, chạy tuần tự
27 request và ghi `outputs/evaluation/query-scenarios/summary.json` cùng chín
response có ảnh. Lệnh sau tạo hình và bản JSON gọn đi kèm báo cáo. Việc chạy lại
ghi đè đúng các fixture/output có tên này; không thay DB hoặc dữ liệu KTH nguồn.

Catalog/profile được làm nóng bằng `/api/videos` trước phép đo; mỗi request vẫn
giải mã/trích A–F từ đầu. Không loại bản gốc khỏi kết quả upload. Mỗi ca được
kiểm tra điểm giảm dần, support ≥ 0,70 và thứ hạng/điểm giống nhau qua ba lần.
Thời gian HTTP đo từ trước gửi bytes đến sau nhận và đọc JSON, gồm ảnh trung gian;
không gồm thời gian người dùng chọn file hoặc trình duyệt bố trí/phát video.
Đây là đo local trên máy đang sử dụng, không khóa tải nền hay xóa cache hệ điều hành.
Ba lần/ca chỉ phù hợp báo trung vị và khoảng min–max, chưa đủ để báo p95 đáng tin cậy.

Máy đo ngày 26/11/2026: Intel Core i7-1355U, 12 CPU logic, RAM khả dụng cho hệ
điều hành 15,68 GiB; Windows, Python 3.11.9, NumPy 2.4.6, OpenCV 5.0.0.93;
PostgreSQL 16.16 trong Docker Desktop. “15,68 GiB” là tổng RAM hệ điều hành nhận,
không phải RAM còn trống trong khi chạy. Catalog đang phục vụ:
`94351190-59a5-479a-9aa7-d19381abfb85`, M=50, ef_search=200.

## Kết quả và diễn giải

- 8/9 ca trả đủ Top-5. Ca 0,4 s trả `insufficient_features`: 9 cặp/10 frame
  không đủ 25 quan sát; không truy vấn HNSW. Đây là giới hạn thật so với yêu cầu
  trả năm video vô điều kiện, không được gọi là đạt hoàn toàn yêu cầu đó.
- Clip KTH 1,2 s; 2 s; 23 s và 30 FPS đều được phục vụ; bản gốc đứng đầu với
  điểm tương ứng 0,839819; 0,882407; 0,926957; 0,825078.
- Walking độc lập 2 s/20 s: P@5 theo nhãn walking lần lượt 2/5 và 3/5;
  S hạng 1 là 0,487842/0,528103. Cả hai thiếu nhóm D. Hai đoạn cùng một video
  chỉ là kiểm tra tình huống, không phải tập độc lập đủ lớn để ước lượng độ chính xác.
- Hoạt hình ngoài KTH vẫn đủ sáu nhóm và trả năm kết quả với S từ
  0,633447 đến 0,656242. Điểm ngoài miền không nhất thiết thấp hơn điểm cùng chủ đề.
  Cổng chất lượng kiểm tra khả năng đo, không phải bộ nhận diện lớp chưa biết.
- Nhận FPS khác không bảo đảm bất biến theo FPS: giữ khung ở nguồn thấp FPS
  không khôi phục chuyển động đã mất; thu nhỏ cảnh nhiều người có thể làm vùng
  đo không đúng đối tượng. Hình minh họa dùng mốc cố định, có cả ca thất bại.

## Kiểm chứng kèm theo

- 88 bài unittest: 80 qua, 8 bỏ qua theo cờ/tài nguyên tích hợp; bảy bài mới
  kiểm tra FPS, bảo toàn thời lượng, tỷ lệ ảnh, đầu vào lỗi và KTH khớp từng pixel.
- `verify_postgres.py`: 599 video, 3.594 hàng, vector/cờ/chất lượng/profile khớp
  sáu export; kết quả exact cho 599 query khớp trước/sau đọc DB.
- `smoke_test_runtime.py`: upload đổi tên S=1; vector/mask trích lại khớp tuyệt đối;
  cả ca đủ và thiếu dữ liệu có ảnh; WebM trả được; ID lạ và đường dẫn trái phép bị chặn.
- Kiểm thử trực tiếp trên Chrome ngày 26/11/2026 ở cửa sổ desktop: Top-5,
  giải thích điểm, hai mốc ảnh, tải ba loại MP4 mới, từ chối clip 0,4 giây,
  Tab/Enter, phát WebM và tải JSON. Bản xem trước MP4 gốc tải lên không phát
  trong Chrome; truy vấn và ảnh giải mã vẫn hoạt động.

Phân tích bổ sung 41 ca KTH bị từ chối được tái lập bằng
`python scripts/analyze_query_failures.py` (cần `PYTHONPATH=src` và DB chỉ đọc).
Script dùng đúng năm fold và profile fit riêng, xuất `quality-failures.json`
và `quality-failures.png` cạnh tài sản báo cáo; không thay dữ liệu hoặc ngưỡng.
