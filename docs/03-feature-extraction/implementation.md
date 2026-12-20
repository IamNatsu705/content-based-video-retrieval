# Feature extraction implementation

## Hợp đồng triển khai bắt buộc

Tham chiếu [quy ước tài liệu nguồn](../00-source-documents/README.md) và
[đặc tả đặc trưng](../02-features/feature-specification.md). Pipeline trích
toàn bộ sáu nhóm `A(16), B(120), C(24), D(84), E(48), F(32)` thành sáu vector
riêng. Biểu diễn ghép tùy chọn có 324 chiều theo đúng thứ tự đó. Không dùng phương án 306 chiều của
bản Markdown cũ, cũng không thay bằng embedding CNN/HOG nếu chưa được yêu cầu
thay đổi đặc tả.

**Nguồn đầu vào của đặc trưng:** chỉ nội dung hình ảnh theo thời gian của file
video. Tên file, tên thư mục, nhãn, metadata, mã người, đường dẫn hoặc kết quả
đánh giá không được đọc để quyết định giá trị vector, trạng thái nội dung,
chuẩn hóa theo lớp hay giá trị thay thế. Metadata kỹ thuật trong container
chỉ được decoder sử dụng để giải mã; không đưa metadata đó vào đặc trưng,
không dùng để chọn/điều chỉnh phép đo. Dùng các giả định lấy mẫu cố định theo
báo cáo. Nếu cần nhận dạng video, dùng ID riêng trong manifest/CSDL, không
mã hóa ID vào vector.

Phải lưu riêng các cờ hợp lệ/tỷ lệ quan sát cho A–F, đặc biệt tương quan C,
các hệ số độ trễ và đỉnh D, các ô F; số 0 điền cho phép đo thiếu không được
diễn giải là chuyển động bằng 0. Giữ quy ước 25 FPS hoặc xử lý nhịp lấy mẫu
khi đầu vào khác FPS trước khi so sánh. Reader xây kho vẫn kiểm tra 25 FPS;
`preprocessing/query_video.py` lấy mẫu MP4 truy vấn mới về 25 Hz, thu nhỏ giữ tỷ lệ
và giữ toàn bộ thời lượng. Xem [thử nghiệm đầu vào mới](../06-evaluation/query-scenarios.md).
Sáu nhóm có CLI độc lập; `features/combined.py` tích hợp trích query và giải mã
một lần. Các extractor vẫn tính lại một phần vùng người/flow riêng; chưa có cache
tiền xử lý chung cho cả sáu nhóm. `scripts/build_index.py` nhập sáu export vào PostgreSQL.

## Cách đọc phần 03 và các sai khác đã biết

Phần 01–02 là nguồn yêu cầu và không được sửa để hợp thức hóa code. Phần 03 mô tả
triển khai thực tế, vì vậy phải ghi rõ khi code khớp, khi chỉ chọn một quy ước mà
nguồn chưa khóa, và khi còn sai khác cần sửa bằng phiên bản extractor mới.

Danh sách đối chiếu tập trung nằm tại
[đối chiếu đặc tả và trạng thái triển khai](implementation-conformance-notes.md).
Các điểm chính hiện nay là: A dùng tâm hộp cho hai chiều dịch chuyển tâm; B/D dùng
validity riêng theo ô/hàng thay vì tập `G` chung; E của dự án đã tính theo frame hợp
lệ và không phụ thuộc flow; thứ tự nội bộ B/D/E/F là schema triển khai phải được
reorder khi nhận vector từ source khác. Đây là mô tả trạng thái hiện tại, không phải
thay đổi công thức trong phần 02.

## Bộ đọc frame dùng chung

`cbvr.preprocessing.video_reader.load_gray_video(path)` giải mã từng clip thành
`GrayVideo`: mảng `frames` có dạng `(T, cao, rộng)`, ảnh xám `uint8`, cùng
`fps`, `frame_count` và `pair_count = T - 1`. `frame_pairs()` duyệt đúng các
cặp liên tiếp `(t, I_t, I_{t+1})`, giữ nguyên cả các đoạn chỉ thấy nền để bước
trích đặc trưng tự đánh dấu cặp không đủ dữ liệu người. Mỗi clip được giữ trong
bộ nhớ khi xử lý; không xuất ảnh rời ra `data/processed/`.

Bộ đọc xác nhận file mở được, có ít nhất hai frame giải mã, kích thước frame
nhất quán và FPS bằng 25 như quy ước hiện tại. Video khác FPS được báo lỗi rõ
ràng để sau này bổ sung quy tắc lấy mẫu thời gian trước khi so sánh đặc trưng.
Bước này chỉ giải mã ảnh; mặt nạ, hộp bao, optical flow và vector A–F sẽ được
tính ở các bước tiếp theo.

## Quy ước đầu ra theo nhóm

Triển khai giữ sáu nhóm `A(16)`, `B(120)`, `C(24)`, `D(84)`, `E(48)` và
`F(32)` thành sáu vector riêng để có thể phân tích, chuẩn hóa và đánh giá từng
nhóm. Phép ghép theo thứ tự bắt buộc thành 324 chiều chỉ là một phép chiếu tùy
chọn khi cần biểu diễn toàn bộ đặc trưng; nó không phải định dạng lưu trữ gốc.
Metadata chất lượng vẫn nằm ngoài cả sáu vector.

Sáu nhóm A–F đã có triển khai độc lập; xem
[báo cáo triển khai A](feature-a-implementation.md),
[đánh giá A](../06-evaluation/feature-a-evaluation.md) và
[báo cáo triển khai B](feature-b-implementation.md),
[đánh giá B](../06-evaluation/feature-b-evaluation.md),
[báo cáo triển khai C](feature-c-implementation.md),
[đánh giá C](../06-evaluation/feature-c-evaluation.md),
[báo cáo triển khai D](feature-d-implementation.md),
[đánh giá D](../06-evaluation/feature-d-evaluation.md),
[báo cáo triển khai E](feature-e-implementation.md),
[đánh giá E](../06-evaluation/feature-e-evaluation.md),
[báo cáo triển khai F](feature-f-implementation.md),
[đánh giá F](../06-evaluation/feature-f-evaluation.md). PostgreSQL giữ vector gốc
float64, validity/quality và profile; pgvector giữ bản dẫn xuất cho HNSW.

## Phần đã tích hợp và phần còn lại

Query mới đi qua `extract_all_from_path`; CLI `extract_features.py` và API dùng
cùng pipeline. Sáu CLI toàn kho vẫn là đường tạo JSONL để importer kiểm chứng.
Xem [schema hiện hành](../04-database/database-design.md).

[Chiến thuật checkpoint/resume](extraction-storage-strategy.md) còn là kế hoạch
cho batch tích hợp toàn kho. Không có resume/hash provenance đầy đủ chỉ vì query
đã dùng chung tiền xử lý. Sau thay extractor, phải sinh lại và đối chiếu
[log/ảnh trung gian](../07-demo/intermediate-evidence-guide.md).
