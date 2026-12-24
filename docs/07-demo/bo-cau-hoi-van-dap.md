# Bộ câu hỏi vấn đáp hệ CSDL lưu trữ và tìm kiếm video theo nội dung

139 câu chính theo ba mức, kèm 154 lượt hỏi tiếp. Dấu **★** đánh dấu các câu nên tập trả lời ngay trên máy. Với câu thao tác, hãy để một bạn chọn clip, frame hoặc trường dữ liệu rồi bạn còn lại mở đúng kết quả từ terminal hoặc SQL.

Khi luyện, trả lời câu chính trước rồi nhờ người hỏi chọn nhánh bên dưới. Nếu thầy hỏi “code ở đâu?”, hãy mở tệp ở cuối nhánh, tìm đến đúng hàm hoặc câu SQL và giải thích bằng giá trị của một clip. Với câu về quy ước chọn cảnh hoặc xuất xứ dữ liệu, hãy chỉ căn cứ trong đặc tả.

**Hai lượt thi thử sát với tình huống thầy hay hỏi**

- **Thầy chọn một file.** Em mô tả được cảnh đang thấy, chạy riêng module với file đó, mở kết quả vừa tạo và chỉ được dòng code tính một giá trị trên màn hình không?
- **Thầy chọn một record.** Em đọc được từng trường bằng tiếng Việt, tìm được file tương ứng, nối sang bản ghi liên quan và chỉ được nơi giá trị đi vào phép tìm kiếm không?

## Mức 1 · Nắm được mình có gì (61 câu)

### Đề bài nói “một cảnh” và “cùng chủ đề”

**1.01 ★** Scene (cảnh) là gì? Nếu phải giải thích cho một bạn chưa xem bộ KTH, em định nghĩa “một cảnh trong bộ dữ liệu của em” bằng một câu như thế nào?

- **Hỏi tiếp.** Đoạn nào trong đặc tả ghi quy ước về cảnh của nhóm? Khi lần theo mã trích, em thấy đầu vào là một clip hay một danh sách các mốc cảnh? [dataset-specification.md](../../docs/01-dataset/dataset-specification.md)
- **Hỏi sâu hơn.** Nếu em nói “code tự cắt cảnh”, em chỉ được hàm trả ra các cặp mốc đầu–cuối không? Nếu em chỉ tìm được vòng lặp theo file, em sẽ diễn đạt lại kết luận thế nào? [combined.py](../../src/cbvr/features/combined.py)

**1.02 ★** Em mở một clip cụ thể và chỉ những dấu hiệu khiến em xem nó là một cảnh. Nếu che tên và nhãn đi, em còn căn cứ nào để bảo vệ cách gọi đó?

- **Hỏi tiếp.** Em lấy hai frame ở hai thời điểm để kiểm tra bối cảnh liên tục bằng cách nào? Chỉ hai frame đó có đủ kết luận về đoạn nằm giữa không? [video_reader.py](../../src/cbvr/preprocessing/video_reader.py)

**1.03** Frame, cú máy (shot), cảnh (scene) và clip khác nhau ở đâu? Nếu máy quay đổi góc trong khi một người vẫn đang thực hiện cùng hành động, em xác định ranh giới cú máy và ranh giới cảnh theo tiêu chí nào?

- **Hỏi tiếp.** Trong bộ đọc, em tìm được chỉ số frame ở đâu? Có dữ liệu nào ở đó cho biết frame này bắt đầu một cú máy mới không? [video_reader.py](../../src/cbvr/preprocessing/video_reader.py)

**1.04** Một người vỗ tay ba lần liên tiếp trong cùng một khung cảnh. Em đếm được bao nhiêu chu kỳ động tác, bao nhiêu cảnh theo quy ước của nhóm và bao nhiêu đối tượng được lưu để tìm kiếm?

- **Hỏi tiếp.** Em chỉ vòng lặp quyết định số dòng JSONL đầu ra. Nếu em vỗ tay thêm một lần trong cùng file, số dòng hay giá trị trong dòng sẽ thay đổi? [extract_feature_a.py](../../scripts/extract_feature_a.py)

**1.05** “Cùng chủ đề” trong đề bài nghĩa là gì đối với kho này? Vì sao một clip boxing và một clip walking đều thuộc phạm vi em chọn? Em cho một ví dụ ngoài phạm vi và giải thích ranh giới ấy được không?

- **Hỏi tiếp.** Tiêu chí cùng chủ đề thuộc bước sưu tầm hay được kiểm tra trong code? Nếu đưa một MP4 có chủ đề khác vào bộ đọc, nó kiểm tra thuộc tính nào của file? [dataset-specification.md](../../docs/01-dataset/dataset-specification.md)

**1.06** “Độ dài phù hợp để chứa một cảnh” được em xét bằng tiêu chí nào? Nếu thầy đưa hai clip dài bằng nhau, em cần xem điều gì trong từng clip để quyết định có đưa vào bộ dữ liệu?

- **Hỏi tiếp.** Kiểm tra “đủ frame để xử lý” nằm ở đâu? Qua được dòng kiểm tra ấy đã cho biết clip chứa trọn một động tác chưa? [video_reader.py](../../src/cbvr/preprocessing/video_reader.py)

### Mở bộ dữ liệu và mô tả bằng lời

**1.07 ★** Thầy chọn ngẫu nhiên một tệp trong `data/raw/`. Em mở clip, che tên tệp và mô tả trong 30 giây: ai hoặc cái gì xuất hiện, chuyển động nào diễn ra, ở đâu trong khung hình, nền và máy quay thế nào?

- **Hỏi tiếp.** Em chọn một frame minh họa cho lời mô tả rồi chỉ vùng nào trong mặt nạ trùng với người em nhìn thấy được không? [person_region.py](../../src/cbvr/preprocessing/person_region.py)

**1.08** Bộ video có tên gì, do ai xây dựng, nhóm lấy phần nào của bộ gốc? Em phân biệt những gì nhóm sưu tầm và những gì nhóm tự làm như thế nào?

- **Hỏi tiếp.** Em mở căn cứ nào cho xuất xứ của clip, rồi mở tệp mã nào cho thấy bước đầu tiên nhóm thực hiện trên chính clip đó? [dataset-specification.md](../../docs/01-dataset/dataset-specification.md)

**1.09** Khi tìm thấy một động tác giống truy vấn ở giữa một clip, kết quả hiện tại nhận diện cả file hay ghi cả mốc bắt đầu và kết thúc động tác? Em mở một kết quả để kiểm chứng được không?

- **Hỏi tiếp.** Đoạn nào tạo một phần tử trong danh sách kết quả? Em đọc các khóa để kiểm tra kết quả định vị tới file hay tới một khoảng thời gian bằng cách nào? [engine.py](../../src/cbvr/retrieval/engine.py)

**1.10 ★** Em đếm trực tiếp số MP4 theo từng thư mục như thế nào? Tổng bao nhiêu, có đạt yêu cầu 500 không, lớp nào thiếu một clip so với các lớp còn lại?

- **Hỏi tiếp.** Em chỉ đoạn duyệt cây thư mục rồi đối chiếu danh sách đầu vào với số file hoàn tất trong log. Nếu hai số khác nhau, em tìm file lỗi ở đâu? [extract_feature_a.py](../../scripts/extract_feature_a.py)
- **Hỏi sâu hơn.** Giả sử đếm đủ file nhưng thiếu một record B, em sẽ đối chiếu những ID nào để tìm clip cần kiểm tra? [catalog.py](../../src/cbvr/retrieval/catalog.py)

**1.11** Tên tiếng Việt của từng lớp là gì? Em chỉ ra được một clip đại diện cho mỗi lớp và mô tả dấu hiệu nhìn thấy để gọi tên động tác đó không?

- **Hỏi tiếp.** Khi đánh giá, code lấy tên lớp của một clip từ đâu? Nếu đổi tên thư mục nhưng giữ nguyên pixel, đại lượng đánh giá nào có thể đổi? [evaluate_feature_a.py](../../scripts/evaluate_feature_a.py)

**1.12** Trong `person01_boxing_d1.mp4`, từng phần của tên biểu thị gì? Có bao nhiêu người, bao nhiêu điều kiện quay, và mã điều kiện ứng với những thay đổi nào?

- **Hỏi tiếp.** Em chỉ dòng tách mã người khỏi tên file. Mã đó đi vào bước chia tập ở đâu, và em kiểm tra thế nào để biết nó có đi vào bộ trích đặc trưng hay không? [benchmark_runtime.py](../../scripts/benchmark_runtime.py)

**1.13 ★** Em mở hai clip cùng hành động nhưng khác người hoặc điều kiện quay. Điều gì giống nhau về nội dung? Em chỉ ra hai khác biệt nhìn thấy ở những giây nào?

- **Hỏi tiếp.** Nếu khác biệt em vừa chỉ là trang phục, em lần từ vùng áo trên frame đến phép đo mức xám của E như thế nào? [feature_e.py](../../src/cbvr/features/feature_e.py)

**1.14** Em mở hai clip khác hành động nhưng có nền và dáng người khá giống nhau. Nếu chỉ dừng ở một ảnh, điều gì dễ gây nhầm? Khi phát tiếp, em thấy dấu hiệu nào giúp phân biệt?

- **Hỏi tiếp.** Em mở một phép đo dùng hai frame liên tiếp. Nếu thầy chỉ cho em đúng một ảnh tĩnh, phép đo đó còn thiếu đối số nào? [feature_b.py](../../src/cbvr/features/feature_b.py)

**1.15** Clip ngắn nhất và dài nhất khoảng bao lâu? Em tìm được chúng trên máy bằng cách nào? Hai clip có thời lượng bằng nhau có thể khác nhau về nội dung ra sao?

- **Hỏi tiếp.** Chỉ dùng các trường đã lưu, em viết được câu SQL xếp video từ ngắn nhất đến dài nhất không? Em đối chiếu kết quả với một file thật bằng cách nào? [001_initial.sql](../../database/migrations/001_initial.sql)

**1.16** Một clip có đoạn đầu hoặc cuối chỉ có nền trông như thế nào? Đâu là giới hạn khi mô tả cả kho dựa trên vài clip đã xem?

- **Hỏi tiếp.** Ở frame đầu chỉ có nền, em kiểm tra phần tử nào trong mặt nạ, hộp và mảng hợp lệ trước khi kết luận có người? [person_region.py](../../src/cbvr/preprocessing/person_region.py)

### Mở một file và đọc thông số video

**1.17 ★** Em mở thông tin kỹ thuật của đúng clip vừa chiếu và chỉ ra phần mở rộng, container, codec, luồng hình, luồng âm thanh nếu có. MP4 cho em biết điều gì, còn điều gì phải kiểm tra thêm?

- **Hỏi tiếp.** Trong code đọc video, thuộc tính nào do OpenCV trả về? Muốn xác nhận codec và có luồng âm thanh hay không, em cần kiểm tra gì thêm trên file? [video_reader.py](../../src/cbvr/preprocessing/video_reader.py)

**1.18** Một frame là gì? Trên một frame của clip, em chỉ đâu là chiều rộng, chiều cao, gốc tọa độ, trục ngang và trục dọc?

- **Hỏi tiếp.** Thầy chọn điểm có tọa độ x = 30, y = 10 ở frame thứ hai. Em viết biểu thức truy cập pixel nào để tránh đảo hàng với cột? [video_reader.py](../../src/cbvr/preprocessing/video_reader.py)

**1.19** FPS là gì, đơn vị là gì? Em lấy số frame đã đọc và FPS của clip đang mở để tính thời lượng và thời gian giữa hai frame liên tiếp như thế nào?

- **Hỏi tiếp.** Em chỉ hai chỗ ghi FPS nguồn và FPS sau lấy mẫu. Với một file khác 25 FPS, em dùng số nào để đổi chỉ số frame nguồn ra giây? [query_video.py](../../src/cbvr/preprocessing/query_video.py)

**1.20** Độ phân giải, tỷ lệ khung hình và FPS mô tả ba thuộc tính nào? Hai clip có cùng cả ba thông số ấy vẫn có thể khác nhau ở điểm nào?

- **Hỏi tiếp.** Em đọc kích thước từ mảng ảnh đã giải mã ở đâu? Nếu một frame giữa clip đổi kích thước thì nhánh code nào được thực hiện? [video_reader.py](../../src/cbvr/preprocessing/video_reader.py)

**1.21** Em in ra `frames.shape`, `frames.dtype` và giá trị tại một pixel được thầy chỉ. Ba trục của mảng là gì, số ở pixel biểu thị gì?

- **Hỏi tiếp.** Đặt điểm dừng trước và sau phép chuyển xám, em in hình dạng hai mảng nào để biết chiều kênh màu đã thay đổi? [video_reader.py](../../src/cbvr/preprocessing/video_reader.py)

**1.22** Trên clip có T khung hình, em đếm được bao nhiêu cặp liên tiếp? Cặp đầu và cặp cuối gồm những frame mang chỉ số nào trong Python?

- **Hỏi tiếp.** Trong vòng lặp sinh cặp, vì sao ở lượt cuối truy cập frame kế tiếp vẫn nằm trong mảng? Thử kiểm tra với clip chỉ có hai frame? [video_reader.py](../../src/cbvr/preprocessing/video_reader.py)

**1.23** Số file đếm được, số file mở được và số file trích đủ sáu bản ghi nhóm là ba phép kiểm tra nào? Em sẽ mở bằng chứng nào cho từng con số?

- **Hỏi tiếp.** Em tự đối chiếu danh sách đường dẫn trên đĩa với các khóa của sáu file xuất bằng cách nào để tìm đúng video bị thiếu? [catalog.py](../../src/cbvr/retrieval/catalog.py)

### Sơ đồ, mã nguồn và các khối chạy riêng

**1.24 ★** Em vẽ hai đường đi trên cùng một sơ đồ: từ các clip trong kho đến CSDL đã sẵn sàng, và từ một file mới đến năm kết quả. Ở mỗi mũi tên, em đang truyền file, mảng ảnh, vectơ, ID hay điểm?

- **Hỏi tiếp.** Ở mỗi đường đi em chỉ hàm đầu tiên cần đọc MP4. Khi tìm theo ID có sẵn, chỗ nào cho thấy chương trình có thể lấy vectơ đã lưu? [build_index.py](../../scripts/build_index.py)

**1.25** Trong `src/cbvr/`, thư mục nào đọc khung hình, thư mục nào tính A–F, thư mục nào ghi PostgreSQL và thư mục nào xếp hạng? Chọn một bước và chỉ hàm thực hiện.

- **Hỏi tiếp.** Em chọn khối trích đặc trưng, mở nơi gọi nó và lần tới kiểu dữ liệu trả về. Khối kế tiếp dùng trường nào của kết quả ấy? [combined.py](../../src/cbvr/features/combined.py)

**1.26** Khi thầy chỉ vào một script trích đặc trưng, em tìm hàm tính thật trong `src/` bằng cách nào? Em chỉ được dòng đọc đầu vào, dòng gọi hàm và dòng ghi đầu ra chứ?

- **Hỏi tiếp.** Em đặt điểm dừng ngay trước khi ghi một dòng. Biến nào chứa kết quả số và biến nào chỉ phục vụ vẽ ảnh? [extract_feature_a.py](../../scripts/extract_feature_a.py)

**1.27 ★** Từ terminal, em chạy riêng bước ảnh xám trên một file do thầy chọn như thế nào? Em mở được ảnh hoặc video vừa sinh và chỉ đúng frame tương ứng trong clip gốc không?

- **Hỏi tiếp.** Tham số nào chọn riêng bước ảnh xám? Tại đâu trong script em đối chiếu số frame đầu ra với số frame đầu vào? [visualize_preprocessing.py](../../scripts/visualize_preprocessing.py)

**1.28 ★** Giữ nguyên file, em chạy riêng bước tìm vùng người rồi chỉ mặt nạ và hộp bao. Pixel trắng, pixel đen, viền hộp và một khung hình bị đánh dấu thiếu lần lượt có nghĩa gì?

- **Hỏi tiếp.** Em chỉ lệnh tạo hộp từ các pixel của mặt nạ. Nếu có vài pixel chuyển động nhưng hộp quá thấp, ba mảng kết quả tại frame đó chứa gì? [person_region.py](../../src/cbvr/preprocessing/person_region.py)
- **Hỏi sâu hơn.** Nếu hộp hợp lệ ở frame hiện tại nhưng mất ở frame kế tiếp, em chỉ phép đo A nào còn được thử và cờ nào sẽ giữ giá trị sai? [feature_a.py](../../src/cbvr/features/feature_a.py)

**1.29** Em chạy riêng bước optical flow cho cùng clip. Vị trí, hướng và màu hoặc độ dài của ký hiệu chuyển động trên đúng loại ảnh em đang chiếu biểu thị gì? Đâu là chú giải trong code?

- **Hỏi tiếp.** Em chỉ chỗ tính flow và chỗ đổi flow thành màu. Nếu thay giới hạn hiển thị, mảng nào em cần so trước và sau để biết phép đo có đổi không? [visualize_preprocessing.py](../../scripts/visualize_preprocessing.py)

**1.30 ★** Em chạy riêng `scripts/extract_feature_a.py` trên file vừa chọn, ghi kết quả vào thư mục mới và mở đúng một dòng JSONL. Đâu là vectơ, tên từng chiều, chất lượng phép đo và ảnh chẩn đoán?

- **Hỏi tiếp.** Em lần từ dòng gọi bộ trích tới chỗ ghi một chiều A ra JSONL. Nếu tắt tùy chọn xuất hình, đoạn tính vectơ có còn chạy không? [extract_feature_a.py](../../scripts/extract_feature_a.py)
- **Hỏi sâu hơn.** Thầy xóa tên chiều và chỉ đúng phần tử số 8 theo chỉ số Python. Em tìm công thức nào để tính lại giá trị đó bằng dữ liệu của một clip? [feature_a.py](../../src/cbvr/features/feature_a.py)

**1.31** Nếu thầy đổi từ nhóm A sang một nhóm bất kỳ B–F, em đổi điểm chạy nào? Em có thể chỉ đầu vào, đầu ra và một giá trị đặc trưng của chính nhóm vừa chạy không?

- **Hỏi tiếp.** Khi đổi từ B sang D, em lần các lời gọi để tìm phép tính B nào được D dùng lại được không? [combined.py](../../src/cbvr/features/combined.py)

**1.32** Em chạy bộ trích tích hợp trên cùng clip. Em tìm sáu nhóm ở đâu trong đầu ra? Bằng cách nào em ghép kết quả chạy riêng với đúng nhóm và đúng clip trong lần chạy tích hợp?

- **Hỏi tiếp.** Trong vòng lặp qua sáu nhóm, biến nào giữ kết quả số và biến nào giữ kết quả trung gian? Thứ tự tên nhóm khớp với thứ tự hàm trích bằng cách nào? [combined.py](../../src/cbvr/features/combined.py)

**1.33** Một file JSON khác JSONL ở đâu? Với một file xuất cả kho, em mở đúng dòng của video thầy chọn bằng cách nào?

- **Hỏi tiếp.** Em chỉ dòng đọc từng record rồi tìm khóa dùng để ghép dữ liệu của sáu file JSONL. Nếu đảo thứ tự dòng của một file, chúng còn ghép đúng không? [catalog.py](../../src/cbvr/retrieval/catalog.py)

**1.34** Em chọn một ảnh trung gian đã tạo và chỉ ra nó thuộc video, nhóm và thời điểm nào. Làm sao biết đó là đầu ra của lần chạy đang trình bày?

- **Hỏi tiếp.** Trong manifest của bộ minh chứng, em tìm đường dẫn đầu vào và thông tin phiên bản mã ở đâu? Đối chiếu chúng với ảnh đang mở bằng cách nào? [generate_intermediate_evidence.py](../../scripts/generate_intermediate_evidence.py)

### Nhận diện sáu bộ đặc trưng

**1.35 ★** Đặc trưng nội dung là gì? Trong một bản ghi, em chỉ ra một giá trị đo từ pixel, một thông số kỹ thuật của video và một định danh; mỗi loại phục vụ việc gì?

- **Hỏi tiếp.** Em mở nơi tạo record rồi chỉ ranh giới giữa đường dẫn lưu kèm và đối số thực sự được truyền vào hàm tính từ ảnh? [extract_feature_a.py](../../scripts/extract_feature_a.py)

**1.36** Em kể tên sáu nhóm bằng tiếng Việt, số chiều của từng nhóm và tổng số chiều. Một chiều, một vectơ nhóm và tập sáu vectơ của một video khác nhau thế nào?

- **Hỏi tiếp.** Hằng số nào cho biết kích thước nhóm? Nếu một vectơ thiếu đúng một chiều, em chỉ nơi nào có thể phát hiện trước khi dùng để tìm kiếm? [combined.py](../../src/cbvr/features/combined.py)

**1.37** Nhóm A đo chuyển động của đối tượng nào so với đối tượng nào? Em chỉ tâm hộp ở hai frame và một chiều A liên quan trực tiếp đến hình vừa chỉ được không?

- **Hỏi tiếp.** Trong vòng lặp cặp frame, em chỉ hai hộp dùng để tính độ dịch tâm. Nếu mất hộp ở frame tiếp theo, phép đo nào vẫn có thể thực hiện trên cặp ấy? [feature_a.py](../../src/cbvr/features/feature_a.py)

**1.38** Nhóm B chia hộp người thành bao nhiêu hàng, cột và hướng? Em chỉ một ô phía trên và một ô phía dưới; chuyển động quan sát trong mỗi ô có thể đến từ đâu?

- **Hỏi tiếp.** Em chọn một pixel nằm trong hộp, lần phép đổi tọa độ sang chỉ số ô và cho biết bộ tích lũy sẽ cập nhật phần tử nào? [feature_b.py](../../src/cbvr/features/feature_b.py)

**1.39** Nhóm C so hai phía nào, trên những hàng nào? Em chọn một cặp vùng ở cùng độ cao và mô tả bằng lời thế nào là cùng hướng vào giữa?

- **Hỏi tiếp.** Chỉ vào hai vùng trên cùng một hàng, em tìm trong code hai thành phần flow ngang nào được ghép để đo chuyển động hướng vào? [feature_c.py](../../src/cbvr/features/feature_c.py)

**1.40** Nhóm D lấy chuỗi nào theo thời gian? Trên đồ thị của một hàng, trục ngang, trục dọc, đoạn trống và một đỉnh biểu thị gì?

- **Hỏi tiếp.** Em chỉ dòng chuyển hoạt động của hai ô B thành tín hiệu một hàng của D rồi chọn đúng một mẫu trên chuỗi để đối chiếu được không? [feature_d.py](../../src/cbvr/features/feature_d.py)

**1.41** Nhóm E làm việc trên ảnh kích thước nào? Em chỉ vùng người, mặt nạ, một dải ngang, một ô xám và một cột histogram trên kết quả của nhóm này?

- **Hỏi tiếp.** Pixel xám có giá trị 128 nằm trong mặt nạ sẽ được tính vào khoảng histogram nào? Dòng code nào quyết định điều đó? [feature_e.py](../../src/cbvr/features/feature_e.py)

**1.42** Nhóm F quan sát vùng nào quanh hộp người? Em chỉ một ô chứa tay nằm ngoài mặt nạ và một pixel được tô là thay đổi trên ảnh minh họa?

- **Hỏi tiếp.** Em chỉ chỗ so hai pixel ở cùng tọa độ của hai frame. Nếu người ở sát mép, chỗ nào xác định số pixel thực sự được dùng làm mẫu số? [feature_f.py](../../src/cbvr/features/feature_f.py)

**1.43 ★** Thầy chọn một số bất kỳ trong vectơ. Em tìm tên chiều, đọc bằng tiếng Việt, nói nó đo gì, thuộc nhóm nào và mở đúng chỗ tạo ra số đó trong code như thế nào?

- **Hỏi tiếp.** Em chỉ chỗ ghép tên với số theo vị trí. Nếu hai tên bị đổi chỗ nhưng độ dài vẫn đúng, kiểm tra kích thước có phát hiện được không? [result.py](../../src/cbvr/features/result.py)
- **Hỏi sâu hơn.** Nếu một lần xuất bị đảo thứ tự hai chiều, ràng buộc trong bảng có đủ phát hiện không? Em cần so thêm với dữ liệu nào ở phía Python? [001_initial.sql](../../database/migrations/001_initial.sql)

### Mở PostgreSQL và đọc một record

**1.44 ★** Em kết nối bằng công cụ SQL, chỉ đúng database, schema `cbvr` và danh sách bảng thực tế. Đây là loại CSDL gì? PostgreSQL và pgvector đóng vai trò gì trong hệ này?

- **Hỏi tiếp.** Em tìm câu lệnh tạo schema và nơi bật phần mở rộng vectơ trong các migration nào? Em dùng truy vấn chỉ đọc nào để xác nhận chúng đã có trong DB? [001_initial.sql](../../database/migrations/001_initial.sql)

**1.45** Trong cách tổ chức dữ liệu của nhóm, byte của video, định danh dẫn tới file, vectơ đặc trưng và chỉ mục tìm kiếm nằm ở đâu? Em mở một ví dụ cho từng loại bằng cách nào?

- **Hỏi tiếp.** Em nhìn danh sách cột ghi vào bảng video. Nếu di chuyển file MP4 sau khi ghi DB, trường nào cần đối chiếu để mở lại đúng clip? [postgres_repository.py](../../src/cbvr/database/postgres_repository.py)

**1.46** Bảng, hàng, cột, kiểu dữ liệu và schema là gì? Em giải thích cả năm khái niệm bằng cùng một bảng đang mở được không?

- **Hỏi tiếp.** Thầy chọn một cột có ràng buộc. Em tìm được tên cột, kiểu, khóa và điều kiện hợp lệ ngay trên khai báo bảng không? [001_initial.sql](../../database/migrations/001_initial.sql)

**1.47 ★** Em tìm catalog đang hoạt động, chọn đúng một hàng `cbvr.videos`, mở file tương ứng rồi đọc `catalog_id`, `video_id`, `frame_count`, `pair_count`, `fps`, `height`, `width`. Giá trị và đơn vị của từng trường là gì?

- **Hỏi tiếp.** Em chỉ thứ tự các giá trị trong hàng Python được ghi xuống bảng. Nếu nghi chiều cao bị đổi với chiều rộng, em kiểm tra bằng frame nào và cột nào? [postgres_repository.py](../../src/cbvr/database/postgres_repository.py)
- **Hỏi sâu hơn.** Nếu hai số bị ghi ngược nhưng đều dương, những ràng buộc hiện có có bắt được lỗi ấy không? [001_initial.sql](../../database/migrations/001_initial.sql)

**1.48** Em xem một hàng `catalogs`. `created_at`, `video_count`, `extractor_version`, `profile_id` và `profile_json` đang mô tả đối tượng nào? Mở đâu để xem bên trong trường JSON?

- **Hỏi tiếp.** Em chọn một tham số trong profile của catalog, chỉ nơi Python đóng gói nó và nơi đọc lại để dùng cho tìm kiếm? [engine.py](../../src/cbvr/retrieval/engine.py)

**1.49** Bảng `active_catalog` có các trường nào? Em lần từ hàng đang hoạt động sang `catalogs` như thế nào? Nếu có nhiều phiên bản, làm sao biết phiên bản nào đang phục vụ?

- **Hỏi tiếp.** Khi nạp catalog, câu SQL nào lần theo con trỏ đang hoạt động? Nếu bảng con trỏ chưa có hàng thì code đi vào nhánh nào? [postgres_repository.py](../../src/cbvr/database/postgres_repository.py)

**1.50 ★** Với đúng `catalog_id` và `video_id` vừa mở, em lấy các hàng ở `feature_groups`, sắp theo `group_code` và đếm chúng. Mỗi hàng đại diện cho cái gì?

- **Hỏi tiếp.** Em chỉ khóa ngăn cùng một video có hai hàng nhóm B trong một catalog. Nếu đổi sang catalog khác thì ràng buộc ấy hoạt động ra sao? [001_initial.sql](../../database/migrations/001_initial.sql)

**1.51 ★** Thầy chọn hàng nhóm A. Em đọc từng trường `group_code`, `dimension`, `vector`, `valid`, `observation_count`, `observation_ratio`, `quality_json`; trường nào là một số, trường nào là một mảng, trường nào có cấu trúc lồng?

- **Hỏi tiếp.** Em chọn một cờ chất lượng của A rồi chỉ những vị trí của mảng valid nhận cờ đó. Đếm số cờ có bằng số phép đo độc lập không? [combined.py](../../src/cbvr/features/combined.py)
- **Hỏi sâu hơn.** Thầy chọn một chiều có giá trị 0 và valid bằng sai. Ở bước chấm điểm, em chỉ được dòng quyết định chiều ấy có góp vào khoảng cách không? [engine.py](../../src/cbvr/retrieval/engine.py)

**1.52** Em lấy phần tử đầu của `vector` và `valid` bằng SQL, rồi chỉ phần tử tương ứng trong Python và tên chiều trong code. Hai bên đánh chỉ số bắt đầu từ đâu?

- **Hỏi tiếp.** Em chọn phần tử cuối của A, lấy tên và giá trị từ Python rồi viết biểu thức SQL lấy đúng giá trị đó từ cùng record? [result.py](../../src/cbvr/features/result.py)

**1.53** Em mở hàng tương ứng trong `search_group_vectors` nếu có. `ann_vector` và `valid_fraction` nói lên điều gì? Cùng video và nhóm ấy thì xem vectơ gốc ở đâu?

- **Hỏi tiếp.** Em chỉ điều kiện khiến một hàng có vectơ gốc nhưng không sinh hàng ANN. Để tìm ví dụ trong DB, em nối hai bảng theo những khóa nào? [postgres_repository.py](../../src/cbvr/database/postgres_repository.py)

**1.54** Em mở `search_runtime_config`, đọc `candidate_limit`, `ef_search` và các trường kết quả hiệu chỉnh đang có. Trường nào là cấu hình, trường nào là số đo và trường nào có thể chưa có giá trị?

- **Hỏi tiếp.** Nếu hai migration ghi hai giá trị mặc định khác nhau, em dựa vào migration nào và hàng cấu hình nào để biết truy vấn hiện dùng giá trị gì? [003_hnsw_only.sql](../../database/migrations/003_hnsw_only.sql)

**1.55** Em mở `schema_migrations`. Mỗi dòng ghi việc gì? Em đối chiếu phiên bản đã áp dụng với file SQL nào để biết cấu trúc thật sau cùng?

- **Hỏi tiếp.** Em chỉ nơi chương trình kiểm tra phiên bản schema. Khi DB thiếu một migration thì bước nào dừng trước khi bắt đầu tìm kiếm? [postgres_repository.py](../../src/cbvr/database/postgres_repository.py)

**1.56 ★** Nếu thầy chọn bất kỳ một cột, em chỉ được bốn chỗ nào: khai báo kiểu/ràng buộc trong migration, chỗ Python ghi giá trị, một giá trị thật trong SQL, và chỗ đọc hoặc sử dụng giá trị ấy?

- **Hỏi tiếp.** Thầy chọn riêng observation_ratio. Em có thể lần từ phép chia của nhóm E đến lệnh ghi, rồi từ lệnh đọc đến điều kiện sử dụng trong tìm kiếm không? [postgres_repository.py](../../src/cbvr/database/postgres_repository.py)
- **Hỏi sâu hơn.** Nếu observation_ratio vừa dưới ngưỡng nhưng mọi giá trị vectơ đều hữu hạn, phần nào của thuật toán đổi kết quả? [engine.py](../../src/cbvr/retrieval/engine.py)

**1.57** Em đếm số video, số hàng đặc trưng gốc, số hàng ANN của riêng catalog đang hoạt động bằng cách nào? Vì sao khi trình bày em phải ghi rõ đang đếm file, video, hàng hay số chiều?

- **Hỏi tiếp.** Em viết truy vấn đếm theo group_code để phát hiện nhóm nào ít hàng ANN hơn. Làm thế nào loại số liệu của catalog cũ khỏi kết quả? [postgres_repository.py](../../src/cbvr/database/postgres_repository.py)

### Đọc kết quả truy hồi

**1.58 ★** Với video đã có trong catalog, hàm tìm kiếm lấy vectơ A–F từ đâu? Với một MP4 mới trên đĩa, hàm nào tạo sáu vectơ ấy?

- **Hỏi tiếp.** Điều kiện nào chọn giữa tra ID và đọc file từ đĩa? Nếu sao nguyên file sang một đường dẫn mới thì code đi theo nhánh nào? [run_search.py](../../scripts/run_search.py)

**1.59** Trong một kết quả Top-5, em chỉ được ID, điểm tương đồng, độ hỗ trợ và các nhóm đã dùng ở đâu? Nhìn vào hai dòng đầu, em kiểm tra thứ tự xếp hạng như thế nào?

- **Hỏi tiếp.** Em chỉ mảng điểm trước khi sắp và biểu thức lấy k vị trí đầu. Chỉ số sau sắp được đổi trở lại thành video_id ở đâu? [engine.py](../../src/cbvr/retrieval/engine.py)

**1.60** Nếu một truy vấn trả ít hơn năm video, em xem những số đếm và cờ chất lượng nào để biết query thiếu đặc trưng hay có quá ít ứng viên đạt điều kiện?

- **Hỏi tiếp.** Nhánh nào trả insufficient_features? Nếu truy vấn vượt qua nhánh này nhưng không ứng viên nào đạt, biến nào cho em thấy hai trường hợp khác nhau? [engine.py](../../src/cbvr/retrieval/engine.py)

**1.61** Trong báo cáo, em mở bảng nào để nói về chất lượng tìm đúng hành động, bảng nào để nói về tốc độ, và bảng nào để so HNSW với xếp hạng chính xác?

- **Hỏi tiếp.** Trong script đối chiếu HNSW, em chỉ đâu là danh sách exact dùng làm mốc và đâu là danh sách được đem ra so? [calibrate_hybrid_search.py](../../scripts/calibrate_hybrid_search.py)

## Mức 2 · Hiểu hệ thống làm gì và làm như thế nào (73 câu)

### Kiểm tra ranh giới cảnh và đơn vị lưu trữ

**2.01 ★** Một file trong kho tương ứng với một cảnh là quy ước khi chọn dữ liệu, kết quả kiểm tra thủ công hay kết quả do thuật toán phát hiện? Em chỉ tài liệu, đầu vào và đoạn code cho thấy nhóm thực sự đã làm tới đâu?

- **Hỏi tiếp.** Trong hàm trích tích hợp, một lần gọi nhận mấy video và trả mấy đối tượng kết quả? Em tìm xem có biến nào lưu ranh giới scene giữa các frame không? [combined.py](../../src/cbvr/features/combined.py)

**2.02** Trong clip walking, vài frame đầu và cuối chỉ có nền. Theo định nghĩa của em, cảnh bắt đầu khi clip bắt đầu, khi người xuất hiện hay khi người bước đi? Mốc cảnh, mốc hành động và mốc đo được đặc trưng có nhất thiết trùng nhau không?

- **Hỏi tiếp.** Em tìm chỉ số đầu tiên có hộp hợp lệ bằng cách nào? Đặt cạnh frame đó, em có bằng chứng gì để nói đây là mốc xuất hiện người hay mốc bắt đầu cảnh? [person_region.py](../../src/cbvr/preprocessing/person_region.py)

**2.03** Có người nói “599 file đọc được thì chắc chắn có 599 cảnh”. Em kiểm tra được phần nào bằng code? Muốn xác nhận phần còn lại, em phải xem nội dung hoặc đối chiếu chú thích nào? Nếu chỉ khớp số frame, em kết luận được đến đâu?

- **Hỏi tiếp.** Biến đếm hoàn tất được tăng sau thao tác nào? Nếu một file ghép hai cảnh vẫn giải mã bình thường, bộ đếm này sẽ tăng mấy lần? [extract_feature_a.py](../../scripts/extract_feature_a.py)

**2.04** Nếu nối một đoạn boxing với một đoạn walking vào cùng một MP4 rồi đưa qua bộ trích hiện tại, em dự đoán có bao nhiêu bộ A–F? Nhìn vào vòng lặp trên frame và khóa của `feature_groups`, em có truy ngược được hai đoạn riêng không?

- **Hỏi tiếp.** Để lấy đặc trưng của riêng đoạn thứ hai bằng SQL, em cần một thông tin định vị nào? Khóa và các cột đang có cho phép truy vấn đó đến đâu? [001_initial.sql](../../database/migrations/001_initial.sql)

### Từ file nén đến các phép đo trên ảnh

**2.05** Em lần theo một lời gọi từ `load_gray_video` đến mảng `GrayVideo`. Việc giải mã, chuyển sang xám, kiểm tra kích thước và đóng file xảy ra ở đâu? Bước nào báo lỗi nếu đầu vào không đạt?

- **Hỏi tiếp.** Em đặt điểm dừng ở lệnh đọc frame. Nếu mở được file nhưng chỉ đọc được một frame, nhánh nào báo lỗi và đoạn nào bảo đảm tài nguyên được giải phóng? [video_reader.py](../../src/cbvr/preprocessing/video_reader.py)

**2.06** Em so sánh đầu vào được chấp nhận bởi bộ đọc video kho và bộ đọc truy vấn. Với video ngang, dọc hoặc nhỏ hơn kích thước đích, em tính kích thước sau xử lý và kiểm tra tỷ lệ khung hình như thế nào?

- **Hỏi tiếp.** Với ảnh dọc 240×480, em thay số vào dòng tính hệ số thu nhỏ rồi dự đoán kích thước truyền cho lệnh resize được không? [query_video.py](../../src/cbvr/preprocessing/query_video.py)

**2.07 ★** Với truy vấn một giây ở 10 FPS và một giây ở 30 FPS, em vẽ vài mốc lấy mẫu đầu tại 25 Hz. Mỗi mốc nhận ảnh nguồn nào? Việc giữ lại cùng một ảnh ảnh hưởng phép đo chuyển động ra sao?

- **Hỏi tiếp.** Ở lượt đọc ảnh nguồn thứ hai, em chỉ giá trị nào quyết định ảnh đó được thêm mấy lần. Test nào kiểm tra đúng cả thứ tự pixel sau lấy mẫu? [query_video.py](../../src/cbvr/preprocessing/query_video.py)
- **Hỏi sâu hơn.** Nếu em vô tình lấy frame gần nhất theo phép làm tròn, em chọn tốc độ nguồn và vị trí frame nào để test phát hiện sai lệch? [test_query_video.py](../../tests/test_query_video.py)

**2.08** Khi so một clip ngắn với một clip dài, bước nào còn giữ toàn bộ trục thời gian, bước nào biến số quan sát thay đổi thành số chiều cố định? Giới hạn thực tế của “độ dài tùy chọn” nằm ở đâu?

- **Hỏi tiếp.** Trong một lần trích, em so shape của mảng chuyển động từng cặp với shape của vectơ A cuối. Nếu số frame tăng gấp đôi, mảng nào tăng theo? [feature_a.py](../../src/cbvr/features/feature_a.py)

**2.09** Em giải thích quá trình tạo mặt nạ theo thứ tự từ frame gốc, dấu hiệu chuyển động, sai khác với nền, chọn vùng liên thông đến hộp người. Nếu chỉ dùng sai khác giữa hai frame, phần thân ít cử động sẽ ra sao?

- **Hỏi tiếp.** Em lần từ hạt chuyển động đến hàm chọn thành phần liên thông. Nếu có hai vùng cùng chuyển động, tiêu chí trong code ưu tiên vùng nào? [person_region.py](../../src/cbvr/preprocessing/person_region.py)

**2.10** Em lấy một hộp `(x, y, w, h)` trong code, vẽ lại trên ảnh, tính tâm và xác định lát cắt NumPy tương ứng. Nếu đổi thứ tự hàng/cột thì em phát hiện lỗi trên ảnh thế nào?

- **Hỏi tiếp.** Em chỉ lát cắt dùng để lấy ảnh trong hộp. Với hộp có x khác y, em lấy một pixel góc để kiểm tra bằng tay được không? [feature_e.py](../../src/cbvr/features/feature_e.py)

**2.11** Farnebäck nhận hai ảnh nào và trả mảng có hình dạng gì? Với một pixel có flow `(2, -1)`, em mô tả hướng và đơn vị trong hệ tọa độ ảnh ra sao?

- **Hỏi tiếp.** Em chỉ lời gọi thư viện thực sự tính flow và hai kênh của mảng trả về. Đâu là tham số do nhóm chọn và đâu là phép tính đã giao cho OpenCV? [motion_flow.py](../../src/cbvr/preprocessing/motion_flow.py)

**2.12 ★** Em chỉ các pixel dùng để ước lượng flow thân và flow nền. Em giải thích việc lấy trung vị, trừ hai vectơ và chia theo chiều cao người bằng một ví dụ số nhỏ được không?

- **Hỏi tiếp.** Nếu vùng thân có quá ít pixel, hàm trả gì? Em lần tới một hàm gọi nó và chỉ chỗ phép đo được bỏ qua thay vì ghi là đứng yên? [motion_flow.py](../../src/cbvr/preprocessing/motion_flow.py)

**2.13** Ảnh flow dày của bước tiền xử lý và các mũi tên trên lưới B khác nhau về đại lượng và tỷ lệ hiển thị ở đâu? Em truy từ một mũi tên đang chiếu về giá trị dùng để vẽ như thế nào?

- **Hỏi tiếp.** Giữa flow từng pixel và vectơ vẽ cho một ô, code cộng những giá trị nào rồi chia cho số lượng nào? Nếu ô trống, em đọc cờ nào? [feature_b.py](../../src/cbvr/features/feature_b.py)

### Giải thích từng nhóm A–F và giá trị thông tin

**2.14** Ở A, em liệt kê các phép đo cộng thành 16 chiều theo thứ tự của code. Đâu là chuyển động theo hai trục, đâu là độ lớn, độ ổn định hướng và hình dạng hộp?

- **Hỏi tiếp.** Em chọn một đoạn chỉ số trong vector, chỉ phép gán cho đoạn đó rồi đọc các tên tương ứng. Các tên có cùng thứ tự với kết quả NumPy trên hai trục không? [feature_a.py](../../src/cbvr/features/feature_a.py)

**2.15 ★** Với một chuỗi độ lớn gồm 0, 2, 4, em tính trung bình, độ lệch chuẩn theo quy ước của code, trung vị và hai tứ phân vị thế nào? Những số này cùng cho biết gì về một clip?

- **Hỏi tiếp.** Em chỉ trục dùng để tính độ lớn của mỗi cặp và trục dùng để tổng hợp theo thời gian. Nếu lấy trung bình trước khi tính độ lớn thì kết quả có thể khác thế nào? [feature_a.py](../../src/cbvr/features/feature_a.py)

**2.16** Trong A, nếu ba cặp có độ lớn 2, thiếu, 4, hai trường “trung bình trên cặp hợp lệ” và “trung bình trên toàn bộ cặp” nhận giá trị nào? Có cặp liền kề nào đủ điều kiện để đo biến đổi vectơ không?

- **Hỏi tiếp.** Chỉ hai mẫu số trong code rồi tìm biểu thức kiểm tra hai cặp liền kề. Nếu bỏ cặp giữa khỏi mảng trước khi lấy hiệu, em sẽ tạo ra quan sát giả nào? [feature_a.py](../../src/cbvr/features/feature_a.py)

**2.17** Nếu vật đi sang phải rồi quay lại với cùng độ lớn, độ lớn trung bình và độ nhất quán hướng trong A biến đổi ra sao? Vì sao không thể thay hai trường bằng một số?

- **Hỏi tiếp.** Trong công thức độ nhất quán hướng, lấy chuẩn trước hay sau khi cộng vectơ? Nếu tổng độ lớn bằng 0 thì dòng nào ngăn phép chia không xác định? [feature_a.py](../../src/cbvr/features/feature_a.py)

**2.18** Ở B, từ một pixel tiền cảnh em xác định nó thuộc ô nào, flow tương đối theo thân là bao nhiêu và nó đóng góp vào hai hướng lân cận như thế nào?

- **Hỏi tiếp.** Trong đường chạy thực của nhóm B, em chỉ hai lệnh cộng vào hướng dưới và hướng trên. Ở sát ranh giới 360 độ, chỉ số hướng kế tiếp được tính ở đâu? [feature_b.py](../../src/cbvr/features/feature_b.py)

**2.19** Em suy ra số chiều B từ cấu trúc lưới. Nếu chuẩn hóa histogram riêng từng ô thay cho cách code đang làm, thông tin về vùng tay chuyển động mạnh hơn vùng chân sẽ thay đổi ra sao?

- **Hỏi tiếp.** Em chỉ biến làm mẫu số cho 96 phần tử histogram. Tổng phần histogram nên bằng bao nhiêu khi có chuyển động hợp lệ, và có nên kiểm tra cả 120 chiều theo cách ấy không? [feature_b.py](../../src/cbvr/features/feature_b.py)

**2.20** Ở C, em chỉ trên ảnh phần hỗ trợ được mở rộng trong hộp. Khi tính hoạt động bên trái và bên phải, tử số và mẫu số là gì? Nếu chỉ chia cho số pixel tiền cảnh thì đại lượng sẽ đổi nghĩa thế nào?

- **Hỏi tiếp.** Em chỉ cách code đếm diện tích nửa ô và số pixel hỗ trợ. Nếu giảm mặt nạ còn một nửa nhưng giữ nguyên hộp, đại lượng nào ở mẫu số vẫn giữ nguyên? [feature_c.py](../../src/cbvr/features/feature_c.py)

**2.21** Với hai tay có mức hoạt động bằng nhau, làm sao C phân biệt cùng hướng vào trong và cùng hướng ra ngoài? Vì sao một tỷ số cân bằng lớn chưa đủ để kết luận người đang vỗ tay?

- **Hỏi tiếp.** Em theo một flow ngang dương ở nửa trái và một flow ngang âm ở nửa phải qua các phép tính. Hai giá trị ấy đi vào chỉ số hướng nào? [feature_c.py](../../src/cbvr/features/feature_c.py)

**2.22** Em dựng hai chuỗi hoạt động trái/phải ngắn và giải thích tương quan dương, âm, gần 0. Khi một chuỗi hằng, trường giá trị và cờ tương quan trong nhóm C được ghi thế nào?

- **Hỏi tiếp.** Ở nhánh phương sai quá nhỏ, em chỉ phần tử vectơ và phần tử cờ được ghi. Truy hồi có phân biệt trường hợp đó với tương quan đo được bằng 0 không? [feature_c.py](../../src/cbvr/features/feature_c.py)

**2.23** Ở D, em lần từ hai ô trong một hàng của B đến chuỗi hoạt động, đoạn liên tục hợp lệ dài nhất và bước loại xu hướng. Nếu nối hai đoạn qua khoảng thiếu, điều gì xảy ra với ý nghĩa của độ trễ?

- **Hỏi tiếp.** Nếu hai đoạn hợp lệ dài bằng nhau, hàm chọn đoạn giữ đoạn nào? Em chỉ phép so sánh quyết định và đưa một chuỗi cờ ngắn để kiểm tra? [feature_d.py](../../src/cbvr/features/feature_d.py)

**2.24** Với FPS của kho, một độ trễ 5 frame tương đương bao nhiêu giây? Hệ số tương quan tại độ trễ ấy so hai đoạn nào, và điều kiện nào để hệ số được xem là đo được?

- **Hỏi tiếp.** Em chỉ hai lát cắt của chuỗi tại độ trễ đã chọn. Nếu tăng độ trễ nhưng giữ nguyên số frame, điều kiện nào làm hệ số mất hiệu lực? [feature_d.py](../../src/cbvr/features/feature_d.py)

**2.25** Em phân biệt ba phần của D: hệ số ở các độ trễ cố định, vị trí/cường độ đỉnh và mức hoạt động theo bốn đoạn. Chúng cộng thành bao nhiêu chiều? Nếu không tìm được đỉnh thì phần nào vẫn có thể hợp lệ?

- **Hỏi tiếp.** Em chỉ các vị trí dùng để chia bốn đoạn thời gian. Nếu các frame giữa bị thiếu, code có dồn những quan sát còn lại về đầu clip không? [feature_d.py](../../src/cbvr/features/feature_d.py)

**2.26** Ở E, em mở cặp ảnh xám và mask 32×32, giải thích cách nội suy từng loại. Từ một dải ngang, một ô lưới và một tập pixel thuộc người, em tính lần lượt được ba kiểu giá trị nào?

- **Hỏi tiếp.** Tại hai lời gọi resize, em chỉ kiểu nội suy cho ảnh và cho mask. Nếu mask bị tạo thêm mức xám trung gian thì bước đếm pixel nào sẽ bị ảnh hưởng? [feature_e.py](../../src/cbvr/features/feature_e.py)

**2.27** Với hai ô có cùng độ sáng trên phần người nhưng tỷ lệ diện tích người khác nhau, giá trị ô xám của E có giống nhau không? Chiều nào của E dễ chịu ảnh hưởng của áo sáng hoặc tối?

- **Hỏi tiếp.** Em chọn một ô rồi chỉ phép nhân với mask và phép lấy trung bình. Code có chia cho riêng số pixel người trong ô không? [feature_e.py](../../src/cbvr/features/feature_e.py)

**2.28** Ở F, em vẽ miền đo từ một hộp người sát mép ảnh rồi chia lưới. Vì sao thứ tự “chia lưới” và “cắt theo biên ảnh” ảnh hưởng đến việc một chiều luôn đại diện cho cùng vị trí quanh người?

- **Hỏi tiếp.** Em chỉ thứ tự hai thao tác tạo mép lưới và giới hạn vào kích thước ảnh. Khi cột ngoài cùng biến mất, các cột còn lại có bị đánh lại số không? [feature_f.py](../../src/cbvr/features/feature_f.py)

**2.29** Với một ô F có 20 pixel trong ảnh, 5 pixel vượt ngưỡng và 3 pixel bằng đúng ngưỡng, giá trị quan sát của ô là bao nhiêu? Nếu ô hoàn toàn ngoài ảnh, giá trị và cờ sẽ được đọc ra sao?

- **Hỏi tiếp.** Em chỉ toán tử so ngưỡng và mặt nạ ô hợp lệ. Viết một cặp ảnh nhỏ chỉ có pixel chênh đúng ngưỡng, em kỳ vọng thấy tỷ lệ nào? [feature_f.py](../../src/cbvr/features/feature_f.py)

**2.30 ★** Em chọn hai clip jogging/running hoặc boxing/handclapping. Trước khi chạy, em dự đoán nhóm nào giúp phân biệt và nhóm nào dễ giống nhau; sau khi chạy, chiều cụ thể hoặc điểm nhóm nào ủng hộ hay bác bỏ dự đoán?

- **Hỏi tiếp.** Em lấy cùng hai ứng viên rồi đọc khoảng cách riêng A và C. Đâu là bước biến hai khoảng cách này thành hai đóng góp có thể so trong điểm cuối? [engine.py](../../src/cbvr/retrieval/engine.py)

### Từ đặc trưng trên đĩa đến một bản ghi có thể kiểm tra

**2.31 ★** Em theo một giá trị cụ thể, chẳng hạn `body_motion_mean_x`, từ các cặp ảnh đến công thức NumPy, `named_values`, JSONL và phần tử trong mảng SQL. Nếu che tên file, em dựa vào đâu để biết mình đang đối chiếu đúng hàng và đúng chiều?

- **Hỏi tiếp.** Thầy chọn một cặp frame. Em lần từ a_vectors của cặp đó đến phần tử 0 của vectơ cuối; cặp nào được phép đi vào trung bình? [feature_a.py](../../src/cbvr/features/feature_a.py)
- **Hỏi sâu hơn.** Nếu số đo trong mảng đúng nhưng tên hiển thị sai, em kiểm tra bảng tên hay công thức trước? Em thiết kế một đầu vào chỉ chuyển động ngang để phân biệt hai lỗi thế nào? [result.py](../../src/cbvr/features/result.py)

**2.32** Em phân biệt dữ liệu đa phương tiện gốc, dữ liệu mô tả kỹ thuật, đặc trưng nội dung, cấu hình chuẩn hóa và dữ liệu dẫn xuất tăng tốc bằng mỗi loại một ví dụ trong kho này?

- **Hỏi tiếp.** Em chỉ dữ liệu nào script dựng chỉ mục đọc từ đĩa và dữ liệu nào được tạo trong lần dựng. Nếu chỉ đổi profile, phần nào cần tính lại? [build_index.py](../../scripts/build_index.py)

**2.33** Trong `videos` và `feature_groups`, khóa chính gồm những cột nào? Nếu chỉ dùng `video_id` làm khóa cho cả hai bảng thì có thể biểu diễn sáu nhóm hoặc hai phiên bản catalog của cùng một video ra sao?

- **Hỏi tiếp.** Em tìm hai khai báo PRIMARY KEY rồi dùng cùng một video_id lập ví dụ về hai hàng hợp lệ và một cặp hàng sẽ đụng khóa? [001_initial.sql](../../database/migrations/001_initial.sql)

**2.34** Em vẽ khóa ngoại từ hàng ANN về hàng đặc trưng, rồi về video và catalog. Ở mỗi quan hệ, một hàng phía cha có thể có bao nhiêu hàng con, và điều gì ngăn một hàng con mồ côi?

- **Hỏi tiếp.** Nếu xóa hàng đặc trưng cha, khai báo nào quy định điều xảy ra với hàng ANN con? Em căn cứ vào đâu để biết chiều ngược lại có tác động hay không? [002_hybrid_search.sql](../../database/migrations/002_hybrid_search.sql)

**2.35 ★** Em viết một truy vấn `JOIN` chỉ đọc, bắt đầu từ catalog hoạt động và trả sáu dòng của đúng một clip với mã nhóm, số chiều, độ dài mảng, số quan sát và tỷ lệ. Nếu bỏ điều kiện nối `catalog_id`, kết quả có thể sai khi nào?

- **Hỏi tiếp.** Em lấy một clip xuất hiện ở hai catalog làm ví dụ trên giấy. Điều kiện ON nào loại được dòng ghép nhầm phiên bản? [001_initial.sql](../../database/migrations/001_initial.sql)
- **Hỏi sâu hơn.** Nếu cùng video_id có mặt ở catalog cũ và mới, em chỉ câu lệnh nào trong đường đọc hiện hành chọn phiên bản được phép dùng? [postgres_repository.py](../../src/cbvr/database/postgres_repository.py)

**2.36** Em viết truy vấn tìm các clip thiếu nhóm hoặc có số nhóm khác dự kiến. Khóa chính và `CHECK` trên từng hàng bảo đảm điều gì, còn tính đầy đủ cả sáu hàng được kiểm tra ở bước nào?

- **Hỏi tiếp.** Một video thiếu toàn bộ hàng F có bị phát hiện khi đọc sáu file xuất không? Em chỉ phép so tập ID và phân biệt nó với kiểm tra shape của một hàng? [catalog.py](../../src/cbvr/retrieval/catalog.py)

**2.37** Em lấy ví dụ vectơ sai số chiều, mask sai độ dài, số vô hạn và tỷ lệ quan sát ngoài khoảng. Với từng ví dụ, ràng buộc SQL hoặc bước kiểm tra Python nào phát hiện được?

- **Hỏi tiếp.** Nếu vectơ có đúng số phần tử nhưng chứa NaN, em tìm ràng buộc phát hiện lỗi nào? Test nào kiểm tra lỗi dữ liệu ở tầng DB? [001_initial.sql](../../database/migrations/001_initial.sql)

**2.38** Vì sao `feature_groups.vector` dùng mảng số còn `search_group_vectors.ann_vector` dùng kiểu của pgvector? Nếu cần kiểm toán một điểm cuối, em lấy dữ liệu ở bảng nào và cần đọc thêm trường nào?

- **Hỏi tiếp.** Em lần từ hàm tạo vectơ ANN đến phép tính khoảng cách cuối. Ở bước nào các chiều thiếu được điền số, ở bước nào chúng bị bỏ khỏi phép so? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.39** Em chọn một khóa bên trong `quality_json` của A và một khóa của D. Vì sao các nhóm có thể dùng chung bảng dù phần mô tả chất lượng của chúng khác nhau?

- **Hỏi tiếp.** Em chỉ nơi đóng gói quality thành JSONB và lấy thử một khóa chỉ có ở D bằng SQL. Nếu đem cùng đường dẫn JSON ấy hỏi hàng A thì nhận được gì? [postgres_repository.py](../../src/cbvr/database/postgres_repository.py)

**2.40** Trong một hàng của E và một hàng của F, `observation_count` đếm frame, cặp frame hay số chiều? `observation_ratio` lấy mẫu số nào? Vì sao hai field cùng tên cần đọc cùng `group_code`?

- **Hỏi tiếp.** Trong hàm lấy số quan sát, nhánh nào chọn các khóa cho E và F? Em truy ngược một trong hai tỷ lệ về đúng mẫu số trong bộ trích được không? [combined.py](../../src/cbvr/features/combined.py)

**2.41** Em phân biệt chuẩn hóa lược đồ quan hệ, chuẩn hóa giá trị đặc trưng và chuẩn hóa ảnh người bằng một ví dụ cho từng việc. Tài liệu nào mô tả thiết kế BCNF đề xuất, và em kiểm chứng bảng đang triển khai ở đâu?

- **Hỏi tiếp.** Em chọn một bảng trong sơ đồ đề xuất rồi tra toàn bộ migration. Chỗ nào xác nhận bảng đó đang tồn tại hay mới chỉ có trong thiết kế? [001_initial.sql](../../database/migrations/001_initial.sql)

**2.42** Khi nạp bộ JSONL, importer kiểm tra tập video của A–F ra sao? Nếu một nhóm thiếu đúng một đường dẫn hoặc lặp hai dòng cho cùng video, điều gì phải xảy ra trước khi công bố catalog?

- **Hỏi tiếp.** Nếu một đường dẫn chỉ khác cách viết dấu phân cách, em theo nó qua bước chuẩn hóa khóa. Hai dòng trở thành một khóa ở đâu và khi nào thì bị báo trùng? [catalog.py](../../src/cbvr/retrieval/catalog.py)

**2.43** Trong `write_database`, các bảng được ghi theo thứ tự nào, giao dịch kết thúc ở đâu, và con trỏ catalog hoạt động đổi khi nào? Nếu nạp hỏng giữa chừng thì truy vấn sau đó nhìn thấy phiên bản nào?

- **Hỏi tiếp.** Nếu có lỗi sau khi ghi video nhưng trước khi đổi catalog đang hoạt động, em chỉ phạm vi giao dịch và bài kiểm thử nào xác nhận người đọc vẫn thấy bản đã công bố? [postgres_repository.py](../../src/cbvr/database/postgres_repository.py)
- **Hỏi sâu hơn.** Trong bài test đó, hai đại lượng nào phải được so trước và sau lỗi để chứng minh snapshot cũ còn dùng được? [test_postgres_repository.py](../../tests/test_postgres_repository.py)

### “Nội dung”, “đặc trưng” và “giống nhau” nghĩa là gì?

**2.44 ★** Em muốn tìm giống nhau về điều gì trong video này? Cho ba clip: A và B cùng người, cùng áo nhưng làm hai động tác khác nhau; A và C khác người, khác nền nhưng cùng động tác. Theo mục tiêu đề tài em muốn clip nào gần A hơn, và vì sao thứ tự tính được có thể khác mong muốn?

- **Hỏi tiếp.** Thầy che tên cả ba file. Em chỉ dữ liệu thực sự tham gia tính điểm rồi chọn một đóng góp theo nhóm để giải thích trường hợp xếp hạng trái dự đoán? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.45** Nhãn “vỗ tay” và một giá trị mô tả hai phía cùng chuyển động vào giữa khác nhau thế nào? Ai cung cấp nhãn, đoạn code nào tạo ra giá trị, và có thể xuất hiện giá trị đó ở một clip mang nhãn khác không?

- **Hỏi tiếp.** Em chỉ các đối số của phép tính hướng vào. Đối số nào chứa pixel, flow hoặc hình học, và nhãn lớp xuất hiện lần đầu ở đâu khi đem kết quả đi đánh giá? [feature_c.py](../../src/cbvr/features/feature_c.py)

**2.46** “Nhận diện nội dung” trong đề bài có nghĩa gì với cách nhóm triển khai? Khi có năm láng giềng thuộc ba lớp khác nhau, thuật toán trả về những gì và có thực hiện bước quyết định nhãn cho clip truy vấn không?

- **Hỏi tiếp.** Ở chỗ tạo danh sách kết quả, em tìm được quyết định chọn lớp nào không? Nếu muốn đếm bao nhiêu láng giềng cùng lớp thì code nào ở phần đánh giá làm việc đó? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.47 ★** Đề bài gọi dữ liệu dùng để tìm kiếm là “siêu dữ liệu”. Nếu thầy yêu cầu em viết một truy vấn tìm đúng `video_id` rồi giải thích cách tìm một clip có chuyển động giống nó, hai phép tìm cần đọc những trường nào và dùng phép so sánh nào?

- **Hỏi tiếp.** Em chỉ điều kiện tra đúng ID trong mã đọc catalog và biểu thức sắp theo độ gần trong SQL tìm ứng viên. Với file hoàn toàn mới, phép nào vẫn dùng được? [hybrid_search.py](../../src/cbvr/database/hybrid_search.py)

### Từ hai vectơ đến danh sách Top-5

**2.48** Vì sao không lấy khoảng cách trực tiếp giữa 324 số thô? Em lấy một chiều có thang đo khác và giải thích nó có thể lấn át khoảng cách như thế nào?

- **Hỏi tiếp.** Em lần từ vectơ gốc của một nhóm đến vectơ chuẩn hóa. Dòng nào bảo đảm khoảng cách dùng đúng thang đo đã học cho chính nhóm đó? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.49** Em tính thử z-score khi giá trị là 5, trung bình là 3 và độ lệch chuẩn là 2. Các tham số ấy lấy từ đâu, và chiều có quá ít quan sát hoặc gần như hằng được xử lý ra sao?

- **Hỏi tiếp.** Em chỉ dữ liệu dùng tính mean, scale và active. Nếu chiều chỉ có một quan sát hợp lệ, biểu thức nào quyết định nó có được đem đi so? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.50 ★** Em giải thích ba khái niệm `valid`, `active` và nhóm `usable` trên cùng một ví dụ. Với một số 0 thật và một số 0 điền thiếu, em chỉ ra bước nào còn phân biệt được chúng?

- **Hỏi tiếp.** Em theo một cờ từ quality của nhóm đến valid của một chiều, rồi đối chiếu với active trong profile. Hai cờ này được tạo ở cùng thời điểm không? [combined.py](../../src/cbvr/features/combined.py)

**2.51** Với mask của query là `[đúng, đúng, sai]` và của ứng viên là `[đúng, sai, đúng]`, nếu cả ba chiều đều active thì chiều nào được so? Trước khi dùng khoảng cách ấy, code còn kiểm tra ngưỡng gì?

- **Hỏi tiếp.** Em chỉ phép giao hai mask và cách đếm số chiều chung. Em sẽ in giá trị nào để kiểm tra ví dụ ba chiều trước khi xét ngưỡng? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.52** Khi hai tọa độ chung hợp lệ có chênh lệch z-score là 3 và 4, em tính khoảng cách RMS của nhóm theo những bước nào? Nếu nhầm với tổng bình phương hoặc chuẩn L2 thì kết quả lệch ra sao?

- **Hỏi tiếp.** Em chỉ thứ tự bình phương, nhân mask, cộng, chia và lấy căn. Ngay trước phép căn, với ví dụ đang xét em phải thấy số bao nhiêu? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.53** Từ khoảng cách nhóm đến điểm tương đồng nhóm, `distance_scale` tham gia thế nào? Khi khoảng cách bằng 0 hoặc bằng chính `distance_scale`, em dự đoán điểm nhận được là bao nhiêu?

- **Hỏi tiếp.** Em chỉ hàm hiệu chỉnh distance_scale và phép đổi khoảng cách thành điểm. Nếu hai nhóm có cùng khoảng cách nhưng thang hiệu chỉnh khác nhau thì điểm nào lớn hơn? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.54** Trọng số A–F được khai báo ở đâu? Khi một nhóm thiếu ở một cặp so sánh, mẫu số của trung bình có trọng số lấy từ những nhóm nào? Số chiều của nhóm có quyết định trọng số không?

- **Hỏi tiếp.** Nếu chỉ A và C so được, em chỉ hai biến tích lũy ở tử và mẫu. Trọng số B có còn đi vào điểm của cặp này hay chỉ ảnh hưởng đến độ hỗ trợ? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.55 ★** Em mở kết quả hạng 1 và hạng 2 của cùng query. Dùng `group_distances`, `group_similarities`, `weighted_contributions` và `support`, em tái lập được điểm cuối và giải thích được vì sao hai kết quả đổi thứ tự nếu chỉ nhìn một nhóm không?

- **Hỏi tiếp.** Em tính lại đóng góp của một nhóm cho hạng 2 bằng các trường đã in. Cộng các đóng góp của hạng 2 phải đối chiếu với trường nào, với sai số nào hợp lý? [engine.py](../../src/cbvr/retrieval/engine.py)
- **Hỏi sâu hơn.** Nếu chỉ điểm của một nhóm tăng mà support không đổi, em dùng trọng số thực tế của cặp để dự đoán mức thay đổi của điểm cuối thế nào? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.56** Em phân biệt “điểm giống cao” và “có đủ bằng chứng để so”. Thử tìm hai kết quả có điểm gần nhau nhưng support khác nhau; ngưỡng nào áp cho từng nhóm và ngưỡng nào áp cho cả cặp?

- **Hỏi tiếp.** Em chỉ hai mẫu số dùng cho support và similarity. Nếu ứng viên chỉ so được một nhóm rất giống query, điều kiện nào có thể loại nó trước khi sắp? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.57 ★** Trong `hybrid_search.py`, em chỉ hàm nhận query, đoạn Python dựng SQL, toán tử đo khoảng cách trong PostgreSQL, điều kiện chọn nhóm và chỗ đọc ID trả về. Đoạn nào của `engine.py` nhận những ID ấy để chấm lại?

- **Hỏi tiếp.** Em lần theo một dòng SQL trả về từ video_id đến vị trí trong catalog. Nếu PostgreSQL trả ID nằm ngoài catalog đã nạp, code phát hiện ở đâu? [hybrid_search.py](../../src/cbvr/database/hybrid_search.py)
- **Hỏi sâu hơn.** Nếu video gần nhất theo công thức cuối đã rơi khỏi tập ứng viên, ở bước chấm lại còn cơ hội nào đưa nó trở lại? Em chỉ đối số giới hạn phạm vi chấm ở đâu? [engine.py](../../src/cbvr/retrieval/engine.py)

**2.58** ANN viết tắt của gì? HNSW tổ chức láng giềng theo ý tưởng nào? B-tree phục vụ tra đúng ID khác việc tìm vectơ gần nhất như thế nào?

- **Hỏi tiếp.** Em tìm khai báo USING hnsw cho B và khóa chính của cùng bảng. Mỗi chỉ mục hỗ trợ kiểu truy vấn nào trong ví dụ của em? [002_hybrid_search.sql](../../database/migrations/002_hybrid_search.sql)

**2.59** Vì sao có chỉ mục riêng cho từng nhóm? Điều kiện `WHERE` và phép ép kiểu theo số chiều trong truy vấn phải tương ứng với khai báo chỉ mục thế nào? Em dùng `EXPLAIN` để tìm bằng chứng gì?

- **Hỏi tiếp.** Em lấy đúng kiểu ép vectơ và bộ lọc của nhóm B từ câu truy vấn rồi đối chiếu với migration. Trong kế hoạch truy vấn, em tìm tên chỉ mục nào? [hybrid_search.py](../../src/cbvr/database/hybrid_search.py)

**2.60** Em phân biệt `k` trả cho người dùng, `candidate_limit` mỗi nhóm và `ef_search`. Nếu hai nhóm cùng đưa một ID vào danh sách, hợp ứng viên có bao nhiêu bản sao của video đó?

- **Hỏi tiếp.** Em chỉ chỗ đặt LIMIT trong SQL và chỗ thiết lập ef_search trên kết nối. Thay một giá trị có đồng nghĩa đổi số kết quả cuối người dùng nhận không? [hybrid_search.py](../../src/cbvr/database/hybrid_search.py)

**2.61** Khi dùng chính một video trong catalog làm truy vấn đánh giá, vì sao cần loại nó khỏi danh sách ứng viên? Em chỉ chỗ truyền `exclude_id` và điều kiện loại ID đó trong code.

- **Hỏi tiếp.** Cùng một clip nhưng được sao sang đường dẫn mới, ID truyền để loại trừ có còn khớp ID trong catalog không? Em chỉ phép so khóa quyết định điều đó? [run_search.py](../../scripts/run_search.py)

**2.62** Giả sử A tìm được 50 ứng viên và B cũng tìm được 50, trong đó 20 video xuất hiện ở cả hai nhóm. Có bao nhiêu ID đi tiếp nếu chỉ dùng A và B? Em chỉ đoạn code loại trùng và giải thích vì sao số video đủ điều kiện xếp hạng còn có thể thấp hơn.

- **Hỏi tiếp.** Khi một ID xuất hiện ở hai nhóm, bộ đếm theo nhóm và số phần tử của tập hợp thay đổi khác nhau thế nào? Em chỉ hai lệnh cập nhật tương ứng? [hybrid_search.py](../../src/cbvr/database/hybrid_search.py)

### Đánh giá chất lượng và tốc độ tìm kiếm

**2.63 ★** “Đúng” trong đánh giá của nhóm được định nghĩa thế nào? Với Top-5 có nhãn đúng ở hạng 1, 3 và 5, em tính P@5 và AP@5 theo quy ước dự án ra sao? Đổi vị trí các kết quả đúng thì chỉ số nào đổi?

- **Hỏi tiếp.** Em chỉ chỗ tạo mảng đánh dấu đúng/sai cho năm hạng và chỗ cộng dồn. Nếu chỉ đổi hai hạng 1 và 2, dòng nào có thể cho kết quả khác? [benchmark_runtime.py](../../scripts/benchmark_runtime.py)
- **Hỏi sâu hơn.** Nếu chỉ trả ba video và cả ba đều đúng thì phép tính P@5 trong code dùng mẫu số nào? Nó đo điều gì khác với tỷ lệ đúng trong ba kết quả đã trả? [benchmark_runtime.py](../../scripts/benchmark_runtime.py)

**2.64** Query và gallery là gì? Em mô tả cách chia theo người, nơi fit tham số trong mỗi fold và lúc nào mới dùng nhãn hành động để tính điểm đánh giá?

- **Hỏi tiếp.** Em chỉ hai tập chỉ số của một fold và đối số truyền vào hàm fit. Em kiểm tra giao của tập mã người query và gallery bằng cách nào? [benchmark_runtime.py](../../scripts/benchmark_runtime.py)

**2.65** Em tìm baseline ngẫu nhiên trong báo cáo, giải thích mẫu số và ý nghĩa. Nếu chỉ xét các truy vấn trả đủ năm kết quả và bỏ các ca rỗng, P@5 và độ phủ sẽ dễ bị diễn giải sai ra sao?

- **Hỏi tiếp.** Một query trả danh sách rỗng sẽ tạo dòng số liệu gì? Em theo dòng ấy đến phép lấy trung bình cuối để kiểm tra nó vẫn có trong mẫu số? [benchmark_runtime.py](../../scripts/benchmark_runtime.py)

**2.66** Em đọc bảng theo lớp, chọn lớp tốt và lớp yếu. Có bao nhiêu truy vấn trong mỗi lớp, bao nhiêu truy vấn được phục vụ, đâu là số liệu quan sát được và đâu là giả thuyết của em về nguyên nhân?

- **Hỏi tiếp.** Em tìm đoạn gom các dòng theo nhãn. Làm sao từ các dòng của một lớp em tính lại được cả số query đủ năm kết quả và P@5 của lớp đó? [benchmark_runtime.py](../../scripts/benchmark_runtime.py)

**2.67** Đánh giá riêng A–F kiểm tra giả thuyết gì? Trước khi so hai bảng đánh giá hoặc khẳng định thêm nhóm làm chất lượng tốt lên, em phải kiểm tra chúng có dùng cùng phép chia, mask và tập query hay không như thế nào?

- **Hỏi tiếp.** Em mở một script đánh giá đơn nhóm, chỉ nơi chọn cặp so sánh rồi đối chiếu với benchmark dùng sáu nhóm. Hai báo cáo đang dùng cùng gallery cho từng query không? [evaluate_feature_a.py](../../scripts/evaluate_feature_a.py)

**2.68** Recall@5 của ANN được đối chiếu với danh sách nào? P@5 theo nhãn hành động đối chiếu với cái gì? Nếu hai danh sách chứa cùng năm ID nhưng đổi thứ tự, chỉ số agreement đang dùng phản ứng thế nào?

- **Hỏi tiếp.** Em chỉ phép so sánh có xét thứ tự và phép giao tập ID. Nếu exact trả danh sách rỗng, query đó được đưa vào chỉ số nào? [calibrate_hybrid_search.py](../../scripts/calibrate_hybrid_search.py)

**2.69** Khi so thời gian quét chính xác với HNSW trên các vectơ đã lưu, em bắt đầu và kết thúc phép đo ở đâu? Median và p95 cho biết hai điều gì khác nhau về thời gian tìm kiếm?

- **Hỏi tiếp.** Em xác định hai lần lấy mốc thời gian bao quanh những lời gọi nào. Nếu đã nạp catalog trước khi bấm giờ thì thời gian nạp có nằm trong p95 không? [calibrate_hybrid_search.py](../../scripts/calibrate_hybrid_search.py)

**2.70 ★** Em dùng cùng một video để mở lần lượt ảnh trung gian, vectơ, hàng SQL, danh sách ứng viên và Top-5. Nếu thầy chỉ ảnh hoặc con số ở bất kỳ bước nào, em dùng định danh, chỉ số frame và tên chiều nào để lần ngược về đầu vào?

- **Hỏi tiếp.** Thầy chọn mũi tên trên ảnh A. Em chỉ frame, phần tử trong mảng chẩn đoán và phép tổng hợp đã dùng cặp frame đó; tọa độ dùng để vẽ có cùng đơn vị với số lưu trong DB không? [extract_feature_a.py](../../scripts/extract_feature_a.py)

**2.71** Trong thử nghiệm video mới, một clip cắt từ kho, một clip quay độc lập cùng chủ đề và một clip ngoài chủ đề kiểm chứng ba điều gì khác nhau? Trường hợp nào cung cấp bằng chứng về khả năng làm việc trên nguồn chưa gặp?

- **Hỏi tiếp.** Em mở đoạn tạo bộ truy vấn đối chứng. Trường nào trong manifest cho phép phân biệt nguồn gốc độc lập với bản cắt từ một file có sẵn? [evaluate_query_scenarios.py](../../scripts/evaluate_query_scenarios.py)

**2.72** Em chọn một lần tìm thành công và một lần thiếu quan sát, mở log hoặc JSON tương ứng. Dựa vào mask, số quan sát và trường lý do, em xác định bước đầu tiên khiến hai luồng khác nhau như thế nào?

- **Hỏi tiếp.** Em chọn một query có reason báo thiếu đặc trưng rồi lần ngược từ nhóm bị loại đến điều kiện đầu tiên không đạt. Nếu chỉ nhìn vectơ đã điền 0 thì em bỏ sót bằng chứng nào? [analyze_query_failures.py](../../scripts/analyze_query_failures.py)

**2.73** Nếu thầy yêu cầu chứng minh việc rút gọn code vẫn giữ kết quả tương đương, em so những đầu ra nào trên cùng dữ liệu, trường nào phụ thuộc thời gian chạy, và làm sao tách kiểm tra tương đương khỏi đánh giá tìm đúng hành động?

- **Hỏi tiếp.** Em chỉ điều kiện so ID, vectơ và thông tin chất lượng giữa hai bộ xuất. Nếu chỉ thời gian chạy thay đổi thì em kỳ vọng kết luận đối chiếu thế nào? [compare_feature_exports.py](../../scripts/compare_feature_exports.py)

## Mức 3 · Giải thích ca khó và lý do thiết kế (5 câu)

### Năm tình huống phản biện

**3.01** Thầy đưa hai clip cùng là vỗ tay: một clip người gần như đứng yên nhưng tay cử động, clip kia bị mất mặt nạ ở nhiều frame. Cả hai có nhiều số 0 trong nhóm A. Em sẽ dùng hình trung gian, cờ hợp lệ, số quan sát và điều kiện tìm kiếm để xác định số 0 nào có ý nghĩa và so sánh nào còn đáng tin như thế nào?

- **Hỏi tiếp.** Em đặt điểm dừng ngay trước bước tổng hợp rồi chọn một vị trí có vectơ bằng 0 trong mỗi clip. Hai biến nào giúp em xác định vị trí ấy có được tính vào trung bình không? [feature_a.py](../../src/cbvr/features/feature_a.py)

**3.02** Thầy đưa một video hoạt hình ngoài sáu lớp, hệ thống vẫn trả năm clip KTH với điểm khá cao. Em giải thích năm kết quả ấy thực sự khẳng định điều gì, rồi kiểm tra nhóm đóng góp và hình ảnh nào trước khi kết luận hệ thống tìm sai hoặc nhận ra hành động?

- **Hỏi tiếp.** Với clip hoạt hình, em lần từ nhóm đủ điều kiện đến điểm của một láng giềng. Trong đường đi ấy có bước nào kiểm tra truy vấn thuộc sáu lớp KTH hay không? [engine.py](../../src/cbvr/retrieval/engine.py)

**3.03** Cùng một clip được dùng làm hai truy vấn. Bản gốc có đủ năm kết quả, bản cắt ngắn và đổi FPS cho kết quả rỗng. Em tạo những bản đối chứng nào để tách ảnh hưởng của thời lượng và FPS? Em so số cặp frame, độ phủ và nhóm hợp lệ ở bước nào?

- **Hỏi tiếp.** Em dùng cùng các frame để dựng phép thử chỉ đổi FPS, rồi giữ FPS để thử riêng việc cắt ngắn. Ở mỗi phép thử, em lấy biến nào từ bộ đọc và biến nào từ bộ trích để xác định bước đầu tiên tạo khác biệt? [test_query_video.py](../../tests/test_query_video.py)

**3.04** HNSW khớp Top-5 với quét chính xác trong lần đo trên kho này nhưng có p95 cao hơn. Em giải thích kết quả từ số ứng viên, chi phí gọi PostgreSQL và bước chấm lại thế nào? Nếu kho tăng gấp 100 lần, em sẽ đo lại gì trước khi kết luận?

- **Hỏi tiếp.** Thầy chọn một truy vấn có Top-5 trùng hoàn toàn. Em chỉ hai lời gọi cần đo riêng để biết chi phí nằm ở SQL lấy ứng viên hay ở Python chấm lại? [calibrate_hybrid_search.py](../../scripts/calibrate_hybrid_search.py)

**3.05** Thầy mở một record SQL và thấy giá trị khác kết quả em vừa trích trên file có cùng tên. Em sẽ kiểm tra theo thứ tự nào từ file thực, catalog hoạt động, phiên bản extractor, cách đọc video, chỉ số chiều, mask đến việc đang xem vectơ gốc hay ANN? Dấu hiệu nào đủ để kết luận thật sự có sai lệch dữ liệu?

- **Hỏi tiếp.** Em viết phép đối chiếu chỉ cho một video, một nhóm, một chiều. Em đọc cặp khóa nào từ DB, lấy giá trị và cờ nào từ hai nguồn trước khi mở công thức trích để tìm nguyên nhân? [verify_postgres.py](../../scripts/verify_postgres.py)

## Vị trí để mở khi luyện trên máy

| Khi thầy yêu cầu | Tệp hoặc thư mục trong dự án |
| --- | --- |
| Mở kho video, đối chiếu số lượng và ý nghĩa các điều kiện quay | `data/raw/` · [Đặc tả dữ liệu](../01-dataset/dataset-specification.md) |
| Chạy riêng ảnh xám, vùng người hoặc optical flow | [Script trực quan hóa tiền xử lý](../../scripts/visualize_preprocessing.py) · [Mã tiền xử lý](../../src/cbvr/preprocessing/) |
| Chọn một nhóm và xem công thức, tên chiều, kết quả riêng | [Đặc tả A–F](../02-features/feature-specification.md) · [Mã sáu nhóm](../../src/cbvr/features/) · [Danh mục script](../../scripts/README.md) |
| Chọn ca có đủ hoặc thiếu quan sát để chạy lại | [Hướng dẫn và đường dẫn minh chứng](intermediate-evidence-guide.md) |
| Mở bảng thực tế và tìm chỗ ghi/đọc từng trường | [Ba migration SQL](../../database/migrations/) · [Mã quản trị PostgreSQL](../../src/cbvr/database/postgres_repository.py) |
| Chỉ câu SQL lấy ứng viên và hàm Python xếp hạng cuối | [hybrid_search.py](../../src/cbvr/database/hybrid_search.py) · [engine.py](../../src/cbvr/retrieval/engine.py) |
| Theo đường đi từ truy vấn đến Top-5 trong mã nguồn | [Điểm gọi tìm kiếm](../../scripts/run_search.py) · [Mã xếp hạng](../../src/cbvr/retrieval/engine.py) |
| Tìm số đo và đọc đúng phạm vi thí nghiệm | [Kiểm chứng PostgreSQL](../06-evaluation/postgres-validation.md) · [Đối chiếu HNSW với exact](../06-evaluation/hybrid-search-evaluation.md) · [Thử nghiệm MP4 mới](../06-evaluation/query-scenarios.md) |
