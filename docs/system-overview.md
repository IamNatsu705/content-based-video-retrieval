# Báo cáo tóm tắt hệ thống tìm kiếm video theo nội dung

Cập nhật: **17/12/2026**, dựa trên mã nguồn và tài liệu hiện có. Các số đo bên dưới
thuộc những lần thực nghiệm được ghi ngày, không phải lần đánh giá mới.

Hệ thống nhận một video và tìm tối đa **5 video có nội dung vận động gần nhất**
trong kho. Video được biểu diễn bằng các con số đo từ hình ảnh và chuyển động;
PostgreSQL lưu dữ liệu, HNSW chọn ứng viên, còn Python tính lại điểm để xếp hạng.
Người dùng có thể xem kết quả và ảnh trung gian để hiểu vì sao hai video giống nhau.

## 1. Bài toán và dữ liệu

Kho hiện được mô tả trong báo cáo thực nghiệm gồm **599 video KTH Human Actions**,
thuộc sáu hành động: đấm bốc, vỗ tay, vẫy tay, chạy chậm, chạy và đi bộ. Đây là
bài toán tìm video tương tự trong kho; kết quả không phải lời xác nhận rằng video
truy vấn thuộc một trong sáu hành động đó.

Có hai cách truy vấn: chọn video đã có trong kho hoặc tải lên MP4 mới. Nhãn hành
động, tên file và mã người phục vụ định danh, hiển thị và đánh giá; chúng không
được đưa vào vector nội dung hay công thức tính điểm.

## 2. Hai luồng xử lý chính

```mermaid
flowchart TD
    subgraph Build[Chuẩn bị kho]
        A[599 video MP4] --> B[Trích A–F, mask và chất lượng]
        B --> C[Sáu export JSONL]
        C --> D[Kiểm tra, tạo profile và nhập PostgreSQL]
    end
    subgraph Search[Tìm kiếm]
        Q[MP4 mới hoặc ID trong kho] --> F[Trích hoặc đọc đặc trưng A–F]
        F --> G[Kiểm tra đủ quan sát]
        G --> H[HNSW lấy ứng viên từng nhóm]
        H --> R[Hợp ID và chấm lại A–F trong RAM]
        R --> T[Tối đa 5 video và giải thích điểm]
    end
    D --> H
    D -->|Nạp vector gốc và profile| R
    D -->|Vector video đã có| F
```

**Xây kho:** trích đặc trưng một lần cho các video, kiểm tra sáu export rồi nhập
thành một phiên bản kho, gọi là *catalog*. Profile chứa các tham số chuẩn hóa
và thang khoảng cách dùng chung. Hệ thống công bố catalog mới bằng giao dịch;
nếu nhập lỗi thì rollback, không công bố dữ liệu dang dở.

**Truy vấn:** video có sẵn dùng vector đã lưu. MP4 mới được đọc toàn thời lượng,
chuyển sang ảnh xám, lấy mẫu về **25 Hz** và thu nhỏ vừa khung 160 × 120, giữ tỷ lệ.
Sau đó hệ thống ước lượng vùng người, chuyển động giữa các frame và trích A–F.
MP4 tải lên để tìm kiếm không tự được thêm vào kho.

## 3. Sáu nhóm đặc trưng biểu diễn điều gì?

| Nhóm | Số chiều | Nội dung đo | Trọng số |
| --- | ---: | --- | ---: |
| A | 16 | Dịch chuyển toàn thân, hướng và mức ổn định | 16% |
| B | 120 | Vị trí, hướng và cường độ cử động trong vùng người | 32% |
| C | 24 | Sự phối hợp chuyển động giữa hai phía trái/phải | 16% |
| D | 84 | Nhịp lặp và diễn biến chuyển động theo thời gian | 24% |
| E | 48 | Hình dáng và bố cục mức xám của vùng người | 4% |
| F | 32 | Thay đổi hình ảnh ở vùng xung quanh người | 8% |
| **Tổng** | **324** | Sáu góc nhìn bổ sung cho nhau | **100%** |

Ví dụ, đi bộ và vỗ tay khác nhau ở dịch chuyển toàn thân; vỗ tay và vẫy tay
còn cần so vị trí, hướng và quan hệ cử động. Vì bài toán tập trung vào vận động,
B và D có trọng số cao hơn nhóm ngoại hình E.

Mỗi vector đi kèm **validity mask** cho biết chiều nào đo được và thông tin
**chất lượng** như số quan sát, tỷ lệ quan sát hợp lệ. Giá trị thiếu không được
hiểu thành “không có chuyển động”. [Chi tiết bộ đặc trưng](02-features/feature-specification.md).

## 4. Hệ thống chọn và xếp hạng kết quả ra sao?

**HNSW** là chỉ mục tìm láng giềng gần đúng để chọn một tập ứng viên.
**Exact** tính trên toàn kho, được giữ làm cách đối chiếu ngoại tuyến.

1. **Kiểm tra chất lượng:** nhóm đủ dùng cần ít nhất 25 quan sát, tỷ lệ quan sát
   hợp lệ từ 50% và đủ chiều hợp lệ. Query cần ít nhất hai nhóm, trong đó có
   một nhóm chuyển động A/B/C/D.
2. **Chuẩn hóa:** đưa đặc trưng về cùng thang bằng mean/std của catalog;
   không tính lại profile chỉ từ query hoặc tập ứng viên.
3. **Lấy ứng viên:** dùng tối đa sáu chỉ mục HNSW, mỗi nhóm đủ dùng lấy tối đa
   50 ứng viên theo cấu hình hiện hành; hợp các ID và loại trùng.
4. **Chấm lại:** Python/NumPy so vector gốc trên các chiều hợp lệ chung, đổi
   khoảng cách thành điểm nhóm rồi tính trung bình có trọng số.
5. **Lọc và trả kết quả:** ứng viên cần đủ nhóm chung và `support ≥ 0,70`.
   Support đo mức bằng chứng so sánh được so với query. Các kết quả đạt điều kiện
   được sắp theo điểm giảm dần, lấy tối đa năm.

Điểm nhóm dùng `s_g = 2^(-d_g / m_g)`, với `d_g` là khoảng cách sau chuẩn hóa
và `m_g` là thang khoảng cách của nhóm. Điểm tổng S là trung bình có trọng số
của các nhóm so được. **S càng cao thì càng gần theo phép đo; S = 0,9 không có
nghĩa là đúng 90%.** Thiếu bằng chứng có thể khiến hệ thống trả ít hơn năm hoặc
từ chối truy vấn. [Công thức và điều kiện đầy đủ](05-similarity-search/runtime-search.md).

## 5. PostgreSQL, API và giao diện giữ vai trò gì?

PostgreSQL 16 cùng extension **pgvector** là CSDL duy nhất của runtime.
Trong DBeaver, các bảng của ứng dụng nằm trong **schema `cbvr`**:

| Bảng | Vai trò |
| --- | --- |
| `catalogs` | Phiên bản kho, phiên bản extractor và profile chuẩn hóa |
| `videos` | Định danh và thông tin video trong từng catalog |
| `feature_groups` | Sáu vector gốc float64, mask và chất lượng mỗi video |
| `active_catalog` | Chỉ ra catalog đang được công bố |
| `search_group_vectors` | Vector dẫn xuất float32 phục vụ HNSW |
| `search_runtime_config` | Số ứng viên, `ef_search` và kết quả hiệu chỉnh |
| `schema_migrations` | Phiên bản cấu trúc CSDL |

Kho thực nghiệm 599 video tương ứng **3.594 hàng đặc trưng A–F**. File video nằm
trong `data/`; ảnh, log và export nằm trong `outputs/`, không lưu video dưới dạng
BLOB trong PostgreSQL. API nạp vector gốc và profile vào RAM để chấm lại nhanh.
[Chi tiết lưu trữ](04-database/database-design.md).

**FastAPI** nhận truy vấn, gọi bộ tìm kiếm và cung cấp video/kết quả cho giao diện
HTML/CSS/JavaScript. Giao diện cho xem Top-5, điểm theo nhóm, support, ảnh xám,
mask, vùng người và chuyển động; có thể tải JSON minh chứng. Viewer thí nghiệm
cổng 8001 chỉ đọc log cũ, còn giao diện tìm kiếm chính chạy ở cổng 8000.

## 6. Kết quả đã đo và giới hạn

| Phép kiểm tra | Kết quả đã ghi nhận | Cách hiểu |
| --- | --- | --- |
| Chấm điểm exact, 599 query, năm fold tách người | P@5 **80,10%**, mAP@5 **76,90%** | Đánh giá thăm dò công thức xếp hạng; chưa phải kết quả HNSW trên từng fold |
| Khả năng trả đủ Top-5 trong phép exact | **558/599** query | 41 query không đủ bằng chứng |
| HNSW so với exact trên catalog, 26/11/2026 | Top-5 agreement và Recall@5 **100%** | Khớp trên tập đã đo, không bảo đảm cho mọi query mới |
| Độ trễ p95 của lượt hiệu chỉnh đó | HNSW **25,809 ms**; exact **5,441 ms** | HNSW còn chậm hơn ở kho nhỏ; không gồm đọc/trích MP4 hoặc HTTP |
| Chín tình huống upload MP4 mới | **8/9** trả đủ năm | Clip 0,4 giây bị từ chối; nội dung ngoài KTH vẫn có thể nhận điểm cao |

P@5 là tỷ lệ video cùng nhãn hành động trong năm vị trí đầu, tính trung bình
theo giao thức đánh giá; mAP@5 còn phản ánh việc kết quả đúng xuất hiện ở thứ hạng
cao. Hai chỉ số này khác điểm S của một cặp video. Cấu hình đã được
so sánh trên dataset này nên cần tập kiểm thử mới để đánh giá khả năng tổng quát hóa.
[Nguồn số đo](06-evaluation/evaluation.md) và [thử nghiệm upload](06-evaluation/query-scenarios.md).

Hệ thống phù hợp demo/nghiên cứu về vận động người với cảnh gần miền KTH.
Tách vùng người có thể sai khi nền phức tạp, nhiều người hoặc camera rung.
Cổng chất lượng chỉ kiểm tra khả năng đo, chưa nhận biết chắc chắn nội dung
ngoài miền. Bản local còn cần xác thực, giới hạn tài nguyên, kiểm thử tải và
đồng bộ catalog giữa các worker trước khi triển khai rộng. Thiết kế BCNF đầy đủ
vẫn là hướng mở rộng, chưa phải toàn bộ schema đã triển khai.

## 7. Những file cần nhớ khi làm việc

| Thành phần | Nơi đọc/chạy |
| --- | --- |
| Tiền xử lý và đặc trưng | `src/cbvr/preprocessing/`, `src/cbvr/features/` |
| Lưu trữ và HNSW | `src/cbvr/database/`, `database/migrations/` |
| Chuẩn hóa, quality gate và xếp hạng | `src/cbvr/retrieval/engine.py` |
| API và giao diện chính | `src/cbvr/api/main.py`, `src/cbvr/api/search_static/` |
| Nhập/nâng cấp DB | `scripts/build_index.py`, `scripts/migrate_database.py` |
| Đánh giá công thức exact theo fold | `scripts/benchmark_runtime.py` |
| So HNSW với exact | `scripts/calibrate_hybrid_search.py` |

Với môi trường Python và `.env` đã cấu hình, DB đã nhập kho:

```powershell
docker compose up -d db
$env:PYTHONPATH = "src"
python -m uvicorn cbvr.api.main:app --host 127.0.0.1 --port 8000
```

Mở `http://127.0.0.1:8000/` để tìm kiếm, dùng DBeaver để xem dữ liệu PostgreSQL.
Sau khi công bố catalog mới hoặc đổi cấu hình tìm kiếm, restart API để nạp lại.
Hướng dẫn cài mới và tạo kho ở [README](../README.md) và [demo guide](07-demo/demo-guide.md).
