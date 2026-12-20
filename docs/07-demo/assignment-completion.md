# Đối chiếu đề bài và kịch bản bảo vệ hệ thống

Đề bài gốc ở `docs/00-source-documents/assignment.md` được giữ nguyên. Bản hiện tại
có kho 599 video, sáu nhóm đặc trưng, PostgreSQL, tìm từ file MP4 mới và giao diện giải
thích. Bảng dưới chỉ rõ bằng chứng và giới hạn, tránh coi việc có màn hình là đã
đáp ứng mọi yêu cầu đầu vào.

## Đối chiếu yêu cầu

| Mục đề bài | Phần triển khai và tài liệu | Trạng thái |
| --- | --- | --- |
| 1. Ít nhất 500 video cùng chủ đề, giống và khác nhau | 599 KTH, sáu hành động; docs/01-dataset/dataset-specification.md | Đã có; cùng chủ đề vận động người, khác vị trí cử động, nhịp và dịch chuyển |
| 2. Bộ đặc trưng và giá trị thông tin | docs/02-features/feature-specification.md; docs/03-feature-extraction/feature-a-implementation.md đến feature-f-implementation.md | Đã có A16/B120/C24/D84/E48/F32 và tài liệu lý thuyết, không thay hợp đồng gốc |
| 3. Trích toàn bộ và lưu CSDL | Export A–F, 599 video/3.594 hàng; [lựa chọn PostgreSQL](../04-database/postgres-runtime.md) | PostgreSQL là backend duy nhất, nhập theo snapshot và giao dịch |
| 4. File mới và Top-5 | Upload/CLI, [chín kịch bản thực nghiệm](../06-evaluation/query-scenarios.md) | Đã chạy 0,4–23 s và 10/23,976/25/30 FPS, có nội dung độc lập cùng chủ đề/ngoài KTH; 8/9 ca trả năm, ca 0,4 s thiếu quan sát. Chưa đạt Top-5 vô điều kiện |
| 4.a. Sơ đồ và đầu vào/ra | Sơ đồ và bảng module bên dưới | Có cho cả xây kho và truy vấn |
| 4.b. Kết quả trung gian | Tab bước trung gian và đặc trưng, endpoint explain, smoke PNG/JSON | Có ảnh thật, vector gốc/z-score, mask, điểm nhóm và ca thiếu dữ liệu |
| 4.c. Đánh giá | [Kiểm chứng PostgreSQL](../06-evaluation/postgres-validation.md), [HNSW](../06-evaluation/hybrid-search-evaluation.md), [video mới](../06-evaluation/query-scenarios.md) | Có person folds, baseline, theo lớp, coverage, HNSW/exact và thời gian HTTP; vẫn là thăm dò |
| 5. Demo | [Hướng dẫn chạy](demo-guide.md), giao diện tại `/` | API và dữ liệu đã kiểm tra; nghiệm thu thao tác/bố cục trình duyệt còn cần làm |

## Sơ đồ hệ thống

```text
XÂY KHO NGOẠI TUYẾN
599 MP4 → giải mã → vùng người/flow/sai khác → A–F + mask + quality
        → export JSONL → kiểm tra và fit profile → PostgreSQL snapshot
                                                   │ nạp một lần
                                                   ▼
TRUY VẤN
MP4 mới → toàn thời lượng, lấy mẫu 25 Hz, thu nhỏ giữ tỷ lệ → A–F + mask + quality
ID kho ───────────────────────────────────────────────────→ vector đã lưu
                                                               │
kiểm tra quan sát → z query → HNSW từng nhóm → hợp ID → chấm lại A–F trong RAM
                                                        → support → S → Top-5
ảnh/mask/flow/chuỗi thời gian → tab trung gian                  → giải thích điểm
                                                             → phát video
```

Nhãn hành động và mã người chỉ đi vào module đánh giá để chia fold và chấm đúng/sai.
Không có nhánh đưa nhãn từ tên file vào extractor hoặc bộ tính điểm.

| Module | Đầu vào | Đầu ra | Vì sao tách riêng |
| --- | --- | --- | --- |
| video_reader / query_video | Video kho 25 FPS / MP4 mới FPS dương | Frame xám 25 Hz, số frame và metadata trước/sau thích nghi | Giữ hợp đồng kho; query không bị khóa FPS hoặc cắt về độ dài cố định |
| person_region và motion_flow | Pixel các frame | Mặt nạ, hộp bao, chuyển động | Quan sát được nguồn gốc phép đo, phát hiện lỗi tách người |
| features A–F | Frame và quan sát từ pixel | Sáu vector, validity, quality | Giải thích từng loại thông tin, unit test công thức riêng |
| catalog và postgres_repository | Export hoặc DB | Catalog có phiên bản và profile | Ngăn dữ liệu sai kích thước/khác tập ID, rollback nếu nhập lỗi |
| HybridSearchEngine / PostgresHnswCandidateProvider | Query, profile, chỉ mục HNSW, vector gốc trong RAM | Top-5, d/s từng nhóm, support, đóng góp, số ứng viên | Sáu HNSW đề xuất ứng viên; công thức A–F chấm lại; exact là đối chiếu ngoại tuyến |
| VisualTrace và explanation | Kết quả/diagnostics thật | Ảnh, chuỗi D, 324 giá trị và z-score | Bằng chứng minh họa không can thiệp điểm số |
| FastAPI và giao diện | ID hoặc MP4 | Kết quả, ảnh, video phát được, JSON tải xuống | Dễ chọn query, xem lý do và đưa bằng chứng vào báo cáo |

## Trình bày trong khoảng tám phút

1. **Bài toán và dữ liệu:** mở một video boxing và một video walking. Chỉ ra tay
   cử động so với toàn thân dịch chuyển. Giải thích vì sao A và B/D bổ sung nhau;
   tên hành động trên màn hình chỉ giúp người xem nhận diện.
2. **Tìm kiếm:** chọn `boxing/person01_boxing_d1.mp4`, bấm tìm. Cho xem Top-5,
   điểm số, support và thời gian xếp hạng. Nhấn mạnh catalog dùng vector lưu sẵn.
3. **Bằng chứng không gian:** mở “Các bước trung gian”, bấm “Xem ảnh trung gian”.
   Đọc thông báo đối chiếu vector/mask, phân biệt khớp tuyệt đối với sai số số học
   khi khác nền tảng; chọn ít nhất hai mốc frame. Giải thích ảnh
   xám → mask → hộp → lưới 6×2 → flow tương đối; mũi tên phóng đại 4× để nhìn.
4. **Bằng chứng thời gian và ngoại hình:** chỉ ảnh 32×32 của E, pixel đỏ sai khác F
   và sáu đường hoạt động D. Khoảng trống là thiếu quan sát, không phải giá trị 0.
5. **Từ đo đến điểm:** mở nhóm B trong “Đặc trưng & điểm số”, xem giá trị gốc,
   mask, mean/std và z. Chọn một kết quả, đọc d, m, s và tổng các đóng góp bằng S.
   Không gọi điểm 0,9 là “đúng 90%”.
6. **Tại sao kiến trúc này:** tab “Vì sao chọn?”; trình bày PostgreSQL cho nhiều
   người dùng/máy chủ về sau, snapshot an toàn, HNSW lấy ứng viên và NumPy chấm lại.
   Nêu HNSW p95 25,809 ms so với exact 5,441 ms ở kho 599 video; không khẳng định HNSW nhanh hơn ở quy mô này.
7. **Không chỉ trình diễn ca đẹp:** chọn `boxing/person16_boxing_d2.mp4`.
   Hệ thống báo thiếu; mở nhóm để thấy chỉ 14 quan sát và khoảng 11% coverage.
   Một số chiều vẫn tính được nhưng cả nhóm không đạt ngưỡng tìm kiếm.
8. **File mới và xuất minh chứng:** chọn nguồn “Tải lên”, dùng các MP4 đã tạo bởi
   `evaluate_query_scenarios.py`: `kth-30fps.mp4`, `walking-new-20s.mp4`,
   `outside-animation.mp4`, rồi `kth-10-frames.mp4`. Chỉ FPS/thời lượng trước-sau,
   Top-5, thời gian HTTP và thông báo thiếu dữ liệu. Hoạt hình vẫn có S khoảng
   0,63–0,66: đây là “gần nhất trong kho”, không phải xác nhận cùng hành động.
   Tải JSON để lưu kết quả và ảnh. Bản đổi tên là phép đối chứng, không thay thế
   hai nguồn video độc lập.

## Các câu hỏi cần trả lời được

**Vì sao chọn PostgreSQL dù chỉ có 599 video?** Quyết định còn xét tương lai:
nhiều người dùng, tiến trình và dữ liệu dùng chung. Ràng buộc quan hệ, giao dịch,
array/JSONB và khả năng bổ sung pgvector phù hợp hơn định hướng này. Chấp nhận
chi phí vận hành một dịch vụ DB để không gắn kiến trúc vào file dữ liệu cục bộ.

**Tăng tốc bằng gì, có bỏ sót không?** HNSW lấy tối đa 50 ID mỗi nhóm đủ dùng,
hợp ID rồi chấm vector gốc theo lô. Với `ef_search=200`, Top-5 khớp exact ở 558
truy vấn catalog được phục vụ; chỉ mục gần đúng vẫn có khả năng bỏ sót trên query
mới. Ở 599 video, chi phí SQL khiến HNSW chậm hơn quét RAM trong phép đo hiện tại.

**Vì sao không ép đủ năm?** Không đủ quan sát thì xếp hạng sẽ tạo cảm giác chắc
chắn giả. UI công khai thiếu dữ liệu. Tuy nhiên điều này còn khác yêu cầu Top-5
cho mọi đầu vào; nếu cần đáp ứng tuyệt đối phải thống nhất cách trả kết quả ít
bằng chứng và đánh giá riêng, không lặng lẽ hạ ngưỡng.

**80,10% có phải độ chính xác từng kết quả?** Không. Đó là P@5 trung bình trên
599 truy vấn person-fold, kể cả truy vấn thất bại được tính 0. Điểm S của một cặp
là thang xếp hạng khác hoàn toàn.

## Giới hạn trước khi nghiệm thu toàn bộ

- Reader xây kho giữ 25 FPS; reader query lấy mẫu theo đồng hồ nguồn về 25 Hz,
  giữ toàn thời lượng. Đã đo chín ca; chưa chứng minh chất lượng cho mọi codec,
  FPS biến thiên, cảnh quay hoặc độ dài. Lặp khung nguồn thấp FPS không khôi phục chuyển động.
- 41/599 truy vấn đánh giá thiếu đặc trưng; không gọi hệ thống đáp ứng Top-5 vô điều kiện.
- Nhãn chỉ phục vụ đánh giá nhưng cấu hình đã được so sánh trên dataset này; cần
  tập kiểm thử mới để khẳng định khả năng tổng quát hóa.
- Kiểm tra thủ công trên trình duyệt: chọn nguồn, tab, chọn frame, phát video,
  tải JSON, cửa sổ hẹp và thao tác bàn phím. HTTP và ảnh đã được kiểm tra, bố cục
  và tương tác trực tiếp chưa được xác nhận: lần kiểm tra 26/11/2026, công cụ Windows
  bị dừng vì không xác định được URL trình duyệt đủ chắc chắn.
- Demo local, chưa phải dịch vụ công khai: đã có semaphore giới hạn extraction
  theo worker nhưng chưa có xác thực, rate limit theo người dùng hoặc giới hạn
  đầy đủ tài nguyên decode cho file không tin cậy. Không mở API ra Internet.
