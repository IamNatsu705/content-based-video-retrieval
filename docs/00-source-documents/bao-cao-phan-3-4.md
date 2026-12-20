# CHƯƠNG 4. TRÍCH XUẤT ĐẶC TRƯNG VÀ XÂY DỰNG CƠ SỞ DỮ LIỆU

Chương này trình bày quá trình hiện thực hóa phương pháp đã đề xuất ở Chương 3 trên bộ dữ liệu gồm 599 video KTH [2, 5]. Nội dung tập trung vào tiền xử lý, trích xuất sáu nhóm đặc trưng A–F và tổ chức dữ liệu trong PostgreSQL. Cơ chế lấy ứng viên và xếp hạng của hệ thống được trình bày tập trung ở Chương 5.

## 4.1 Quy trình trích xuất đặc trưng

Tập dữ liệu gồm sáu lớp hành động: boxing, handclapping, handwaving, jogging, running và walking [2]. Mỗi video được chuyển thành sáu nhóm đặc trưng A–F, tổng cộng 324 chiều. Báo cáo dùng thống nhất các thuật ngữ **khung hình**, **mặt nạ vùng người**, **luồng quang học**, **truy vấn**, **kho đối chiếu** và **cờ hợp lệ**. Cờ hợp lệ được lưu cùng vector để phân biệt phép đo bằng 0 với phép đo thiếu. Nhãn hành động, mã người và tên tệp chỉ phục vụ quản lý và đánh giá; chúng không tham gia tạo đặc trưng hoặc tính độ tương đồng. Theo bốn điều kiện ghi hình ở Mục 2.4.3, mã `d1` là ngoài trời, `d2` là ngoài trời có thay đổi tỷ lệ đối tượng, `d3` là ngoài trời có thay đổi trang phục và `d4` là trong nhà.

| Boxing | Handclapping | Handwaving |
| --- | --- | --- |
| ![Khung hình boxing](report-assets/section-3-4/action-boxing.png) | ![Khung hình handclapping](report-assets/section-3-4/action-handclapping.png) | ![Khung hình handwaving](report-assets/section-3-4/action-handwaving.png) |
| **Jogging** | **Running** | **Walking** |
| ![Khung hình jogging](report-assets/section-3-4/action-jogging.png) | ![Khung hình running](report-assets/section-3-4/action-running.png) | ![Khung hình walking](report-assets/section-3-4/action-walking.png) |

**Hình 4.1. Sáu hoạt động trong tập dữ liệu sử dụng.** Mỗi ảnh là khung hình giữa của một video đại diện thuộc lớp tương ứng.

### 4.1.1 Tiền xử lý và xác định vùng người

OpenCV [8] được sử dụng để giải mã video thành chuỗi ảnh xám 8 bit. Với video có $T$ khung hình, hệ thống tạo $T-1$ cặp khung hình liên tiếp để tính chuyển động. Khi xây kho KTH, video được kiểm tra khả năng giải mã, số lượng khung hình tối thiểu, sự ổn định về kích thước và tốc độ 25 FPS theo đặc tả. Với MP4 truy vấn mới, bộ thích nghi ở Mục 5.1 nhận FPS khác rồi đưa về cùng thang thời gian trước khi dùng bộ trích này. Toàn bộ chuỗi được xử lý, không cắt về một độ dài cố định.

Tại mỗi thời điểm $t$, vùng người được biểu diễn bởi mặt nạ nhị phân $M_t$ và hộp bao $\Omega_t$. Thuật toán kết hợp thông tin chuyển động, mức xám và các phép toán hình thái học, sau đó làm ổn định hộp bao theo thời gian. Do ảnh KTH chỉ có độ phân giải 160 × 120, vùng người có thể không được phát hiện tin cậy ở một số khung hình. Trong trường hợp đó, hệ thống đánh dấu phép đo là không hợp lệ thay vì xem vùng thiếu là vùng không có chuyển động.

Cụ thể, hạt chuyển động được tạo từ sai khác với các khung hình kề, làm mờ Gaussian 5 × 5 rồi lấy ngưỡng Otsu [6] có sàn 6 mức xám. Mặt nạ ngoại hình được tạo từ sai khác giữa điểm ảnh và trung vị mức xám của cùng hàng ảnh, với ngưỡng sàn 8. Thành phần ngoại hình chỉ được giữ khi giao với lân cận hạt chuyển động; tiếp đó hệ thống chọn thành phần có giao lớn nhất, đóng/mở hình thái và tìm hộp bao. Cách kết hợp này dựa trên camera gần cố định và nền đơn giản của KTH: hạt chuyển động loại nền tĩnh, còn thông tin mức xám bổ sung phần thân ít chuyển động.

**Bảng 4.1. Tham số tiền xử lý cố định và căn cứ lựa chọn.**

| Tham số | Giá trị | Vai trò và căn cứ |
| --- | ---: | --- |
| Ngưỡng sàn hạt chuyển động | 6 mức xám | Tránh coi thay đổi rất nhỏ do nén ảnh là chuyển động người |
| Ngưỡng sàn ngoại hình | 8 mức xám | Giữ khác biệt người–nền khi Otsu chọn ngưỡng quá thấp |
| Diện tích mặt nạ tối thiểu | 0,0015 diện tích ảnh, khoảng 29 pixel tại 160 × 120 | Loại cụm nhiễu nhỏ trước khi lập hộp |
| Chiều cao hộp tối thiểu | 20 pixel | Điều chỉnh kỹ thuật khi hiện thực hóa để hạn chế phép chia và lưới 6 hàng trên vùng quá nhỏ; ngưỡng này đồng thời bao hàm điều kiện $h_t\geq16$ pixel của nhóm F ở Mục 3.3.6 |
| Tỷ lệ rộng/cao tối đa | 1,5 | Loại vùng trải ngang khó coi là một người đứng/vận động |
| Bán kính lọc trung vị hộp theo thời gian | 2 khung hình mỗi phía | Giảm dao động hộp nhưng không nội suy khung hình đã bị đánh dấu thiếu |
| Farnebäck: tỷ lệ tháp ảnh / số tầng / cửa sổ / số vòng lặp / lân cận đa thức / độ lệch chuẩn đa thức | 0,5 / 3 / 15 / 3 / 5 / 1,2 | Cấu hình luồng quang học cố định cho mọi video |

Các tham số trong Bảng 4.1 được cố định và áp dụng như nhau khi tạo kho và xử lý truy vấn, bảo đảm hai phía dùng cùng không gian đặc trưng.

| Ảnh xám | Mặt nạ người | Hộp/vùng người |
| --- | --- | --- |
| <img alt="Khung hình xám tại 0 giây" src="report-assets/section-3-4/success-0-gray.png" width="128"/> | <img alt="Mặt nạ tại 0 giây" src="report-assets/section-3-4/success-0-mask.png" width="128"/> | <img alt="Hộp người tại 0 giây" src="report-assets/section-3-4/success-0-region.png" width="128"/> |
| **Chuyển động** | **Người 32 × 32** | **Sai khác ảnh** |
| <img alt="Chuyển động tại 0 giây" src="report-assets/section-3-4/success-0-motion.png" width="128"/> | <img alt="Vùng người 32 nhân 32" src="report-assets/section-3-4/success-0-person32.png" style="image-rendering: pixelated" width="128"/> | <img alt="Sai khác tại 0 giây" src="report-assets/section-3-4/success-0-difference.png" width="128"/> |

**Hình 4.2. Kết quả tiền xử lý tại khung hình 0 của video `person01_boxing_d1.mp4`.**

Ở khung hình 0, hộp bao $(x,y,w,h)=(61,13,33,95)$ chứa 1.726 điểm ảnh mặt nạ. Trung vị luồng quang học ở vùng giữa người là $g_0\approx(-0,4270;0,6667)$ pixel/khung hình, còn nền là $c_0\approx(-0,0044;0,0098)$; sau chuẩn hóa, $a_0\approx(-0,0044;0,0069)$. Ở khung hình 67, hộp bao là $(62,16,33,96)$ với 1.743 điểm ảnh mặt nạ và $a_{67}\approx(-0,0051;0,0017)$. Đây là các phép đo trung gian; nhóm A được tổng hợp trên cả video.

| Ảnh xám | Mặt nạ người | Hộp/vùng người |
| --- | --- | --- |
| <img alt="Khung hình xám tại 2,68 giây" src="report-assets/section-3-4/success-3-gray.png" width="128"/> | <img alt="Mặt nạ tại 2,68 giây" src="report-assets/section-3-4/success-3-mask.png" width="128"/> | <img alt="Hộp người tại 2,68 giây" src="report-assets/section-3-4/success-3-region.png" width="128"/> |
| **Chuyển động** | **Người 32 × 32** | **Sai khác ảnh** |
| <img alt="Chuyển động tại 2,68 giây" src="report-assets/section-3-4/success-3-motion.png" width="128"/> | <img alt="Vùng người 32 nhân 32 tại 2,68 giây" src="report-assets/section-3-4/success-3-person32.png" style="image-rendering: pixelated" width="128"/> | <img alt="Sai khác tại 2,68 giây" src="report-assets/section-3-4/success-3-difference.png" width="128"/> |

**Hình 4.3. Kết quả tiền xử lý tại khung hình 67 của video boxing minh họa.** Trong Hình 4.2 và 4.3, các ảnh được hiển thị cùng chiều rộng 128 pixel; ô “Người 32 × 32” chỉ được phóng để quan sát, độ phân giải dữ liệu gốc vẫn là 32 × 32.

| Khung hình 0 · 0,00 s | Khung hình 22 · 0,88 s | Khung hình 45 · 1,80 s |
| --- | --- | --- |
| ![Vùng người khung hình 0](report-assets/section-3-4/success-0-region.png) | ![Vùng người khung hình 22](report-assets/section-3-4/success-1-region.png) | ![Vùng người khung hình 45](report-assets/section-3-4/success-2-region.png) |
| **Khung hình 67 · 2,68 s** | **Khung hình 90 · 3,60 s** | **Khung hình 113 · 4,52 s** |
| ![Vùng người khung hình 67](report-assets/section-3-4/success-3-region.png) | ![Vùng người khung hình 90](report-assets/section-3-4/success-4-region.png) | ![Vùng người khung hình 113](report-assets/section-3-4/success-5-region.png) |

**Hình 4.4. Hộp và vùng người tại sáu mốc của video minh họa.** Cả sáu mốc có vùng người hợp lệ; thống kê A–F được tính trên toàn bộ chuỗi khung hình và cặp khung hình đủ điều kiện.

### 4.1.2 Xây dựng sáu nhóm đặc trưng

Chuyển động giữa hai khung hình liên tiếp được ước lượng bằng phương pháp Farnebäck [3]. Gọi $g_t$ là **trung vị theo từng thành phần** của luồng quang học tại các điểm ảnh người thuộc dải 25%–65% chiều cao hộp, $c_t$ là trung vị luồng quang học nền sau khi loại lân cận người và $h_t$ là chiều cao hộp bao. Vùng tham chiếu cần ít nhất 12 điểm ảnh người. Chuyển động tịnh tiến toàn thân được xác định bởi:

$$
a_t=\frac{g_t-c_t}{H_t},\qquad H_t=\max(h_t,12).
$$

Với mỗi điểm ảnh $p$ thuộc vùng người, chuyển động tương đối so với thân được tính theo:

$$
r_t(p)=\frac{f_t(p)-g_t}{H_t}.
$$

Việc chuẩn hóa theo chiều cao hộp bao giảm ảnh hưởng của thay đổi tỷ lệ người trong ảnh; ngưỡng 12 điểm ảnh ổn định mẫu số khi hộp nhỏ. Từ các tín hiệu này, sáu nhóm đặc trưng được tổng hợp như Bảng 4.2.

**Bảng 4.2. Thành phần của vector đặc trưng 324 chiều.**

| Nhóm | Số chiều | Nội dung biểu diễn | Ví dụ từ video boxing minh họa |
| --- | ---: | --- | --- |
| A | 16 | Dịch chuyển toàn thân, độ ổn định hướng và hình học hộp bao | Trung vị độ lớn $a_t$: **0,002784** |
| B | 120 | Phân bố hướng và cường độ chuyển động trên lưới 6 × 2 | Ô hàng 0, cột 0, hướng 0: **0,002352** |
| C | 24 | Quan hệ chuyển động giữa hai nửa cơ thể theo sáu hàng | Cân bằng: **0,582210**; tương quan: **0,211452** |
| D | 84 | Đặc trưng thời gian, tương quan độ trễ và vị trí đỉnh | Đỉnh tại **27 khung hình**; hệ số **0,599959** |
| E | 48 | Hình chiếu, mức xám và biểu đồ tần suất của ảnh người 32 × 32 | Trung bình dải ngang 0: **0,345652** |
| F | 32 | Tỷ lệ điểm ảnh thay đổi tại 16 ô lân cận vùng người | Trung bình ô (0,0): **0,0001001** |

Các giá trị trong Bảng 4.2 chỉ minh họa kết quả của một video cụ thể. Sáu nhóm được giữ riêng để kiểm tra từng nguồn thông tin và chỉ ghép theo thứ tự cố định khi cần xem vector 324 chiều.

**Nhóm A — dịch chuyển toàn thân (16 chiều).** Bốn chiều đầu là trung bình và độ lệch chuẩn của hai trục $a_t$; bốn chiều tiếp theo là ba phân vị và trung bình độ lớn. Các chiều còn lại lưu mức chuyển động trên toàn số cặp, dịch chuyển tâm trung bình theo hai trục, tính nhất quán hướng, thay đổi giữa hai cặp hợp lệ kề nhau và tỷ lệ rộng/cao của hộp. Chia tổng dịch chuyển cho toàn số cặp giảm phụ thuộc vào độ dài video. A giúp phân biệt người đi/chạy qua ảnh với người chủ yếu cử động tại chỗ, nhưng không đủ một mình để phân biệt walking, jogging và running.

![Chẩn đoán A đủ chiều rộng](report-assets/section-3-4/success-feature-a.png)

**Hình 4.5. Nhóm A: hộp người, tâm và chuyển động toàn thân của video minh họa.**

**Nhóm B — vị trí, hướng và cường độ cử động (120 chiều).** Hộp người được chia 6 hàng × 2 cột. Mỗi ô tích lũy tám hướng của luồng quang học tương đối $r_t$, có trọng số theo độ lớn và phân bổ mềm sang hai hướng lân cận: $12\times8=96$ chiều. Trung bình và độ lệch chuẩn cường độ của 12 ô tạo thêm 24 chiều. Lưới bám theo hộp người để chuyển động tay ở vùng trên và chân ở vùng dưới giữ được vị trí tương đối; biểu đồ hướng được chuẩn hóa chung trên 96 ô. Trong video minh họa, từng ô có 87–114 cặp quan sát trên 114 cặp hợp lệ, nên cờ hợp lệ được lưu riêng theo ô.

![Chẩn đoán B đủ chiều rộng](report-assets/section-3-4/success-feature-b.png)

**Hình 4.6. Nhóm B: lưới 6 × 2, vị trí và hướng luồng quang học tương đối.**

**Nhóm C — phối hợp hai phía (24 chiều).** Ở mỗi hàng trong sáu hàng, hệ thống so cường độ trái/phải bằng tỷ số $\min(L,R)/\max(L,R,\varepsilon)$, tính tương quan Pearson của hai chuỗi và đo chuyển động ngang đồng thời hướng vào/ra trục giữa. Mỗi hàng có bốn trị số, tổng cộng $6\times4=24$. Mặt nạ hỗ trợ được nở trong lân cận $7\times7$ (tối đa 3 pixel mỗi phía) và cắt theo hộp người, đúng thiết kế ở Mục 3.3.3. Cấu hình này được giữ cố định; Chương 5 đánh giá chất lượng truy hồi tổng thể, chưa tách riêng thí nghiệm về ảnh hưởng nhiễu của phép nở. Các phép đo này bổ sung thông tin để phân biệt những cử động tay có quan hệ hai phía khác nhau. Hàng 0 của video minh họa có mức cân bằng khoảng 0,5822, tương quan 0,2115, hướng vào 0,1668 và hướng ra 0,1379.

![Chẩn đoán C đủ chiều rộng](report-assets/section-3-4/success-feature-c.png)

**Hình 4.7. Nhóm C: các cặp nửa trái/phải dùng để đo phối hợp.**

**Nhóm D — nhịp và diễn biến thời gian (84 chiều).** Từ sáu chuỗi mức hoạt động theo hàng, hệ thống tính tương quan ở tám độ trễ 3, 5, 8, 12, 16, 24, 32 và 48 khung hình: $6\times8=48$ chiều. Đỉnh tương quan tại các độ trễ nội bộ của mỗi hàng cho 12 chiều; bốn đoạn thời gian theo thứ tự, mỗi đoạn giữ sáu mức hoạt động trung bình, cho 24 chiều. Ở 25 FPS, tám độ trễ tương ứng 0,12–1,92 giây. Trong video minh họa, hàng 1 có đỉnh ở độ trễ 27 khung hình (1,08 giây) với hệ số 0,6000.

![Chẩn đoán D đủ chiều rộng](report-assets/section-3-4/success-feature-d.png)

**Hình 4.8. Nhóm D: sáu chuỗi hoạt động theo hàng, khoảng liên tục và đỉnh tương quan.** Hàng 0 có đoạn hợp lệ dài nhất 16 cặp; hàng 1 dài 114 cặp và có đỉnh ở độ trễ 27 khung hình.

**Nhóm E — hình chiếu và mức xám (48 chiều).** Mỗi khung hình có vùng người hợp lệ được chuẩn hóa về 32 × 32. Tám dải ngang cho 16 trị số trung bình/độ lệch chuẩn hình chiếu; tám ô lưới 4 × 2 cho 16 trị số mức xám; biểu đồ 16 khoảng cho 16 trị số còn lại. E dùng khung hình có mặt nạ hợp lệ, kể cả khung cuối, độc lập với điều kiện hợp lệ của cặp luồng quang học kề đó. Nhóm này bổ sung thông tin tư thế và diện mạo trong ảnh xám; mức ảnh hưởng của ánh sáng và trang phục được xem xét khi chọn trọng số ở Mục 5.2.

![Chẩn đoán E đủ chiều rộng](report-assets/section-3-4/success-feature-e.png)

**Hình 4.9. Nhóm E: vùng người chuẩn hóa và thống kê hình chiếu/mức xám.**

**Nhóm F — thay đổi ảnh quanh người (32 chiều).** Vùng đo rộng hơn hộp người được chia thành lưới 4 × 4 trước khi cắt theo biên ảnh. Với mỗi cặp khung hình, một điểm ảnh được tính là thay đổi khi sai khác mức xám tại cùng tọa độ lớn hơn 12; trung bình và độ lệch chuẩn tỷ lệ đổi của 16 ô tạo 32 chiều. F ghi nhận cả chuyển động ở gần biên hộp người. Trong video minh họa, 114/114 cặp của F hợp lệ; ô (0,0) có trung bình khoảng 0,0001.

![Chẩn đoán F đủ chiều rộng](report-assets/section-3-4/success-feature-f.png)

**Hình 4.10. Nhóm F: lưới 4 × 4 và mức thay đổi ảnh quanh người.**

Các Hình 4.5–4.10 giữ nguyên nhãn tiếng Anh vì là ảnh xuất trực tiếp từ module chẩn đoán đặc trưng A–F; tên nhóm và các đại lượng được giải thích bằng tiếng Việt trong phần văn bản.

Ngưỡng 12 mức xám ở F, lưới không gian và các độ trễ được cố định theo độ phân giải 160 × 120, tốc độ 25 FPS của KTH và vai trò biểu diễn của từng nhóm.

### 4.1.3 Kiểm soát chất lượng đặc trưng

Hệ thống đánh giá chất lượng theo tỷ lệ khung hình hoặc cặp khung hình có vùng người hợp lệ và số chiều đặc trưng đủ quan sát. Với video minh họa `person01_boxing_d1.mp4`, các nhóm A–D và F dùng được 114/114 cặp chuyển động; nhóm E dùng được 115/115 khung hình. Nhóm D có 71/84 chiều hợp lệ vì một số hàng không có đoạn liên tục đủ dài cho các độ trễ lớn; cờ hợp lệ giữ thông tin này khi so sánh. Khi tỷ lệ quan sát quá thấp, bước kiểm tra chất lượng từ chối truy vấn thay vì xếp hạng trên dữ liệu thiếu.

### 4.1.4 Đối chiếu với đặc tả phần 1–2 và phạm vi sáu vector

Nguồn đối chiếu là Chương 2–3 của báo cáo phần 1–2, đặc biệt Mục 3.2–3.5 về quy ước đo, sáu nhóm đặc trưng và vector tổng hợp. Toàn bộ hệ thống chỉ dùng **sáu vector A16, B120, C24, D84, E48, F32**, tổng cộng 324 chiều. Vector chuẩn hóa phục vụ HNSW được suy ra từ từng nhóm A–F, không phải bộ đặc trưng nội dung thứ bảy. Cờ hợp lệ, số quan sát và tỷ lệ quan sát là thông tin chất lượng ngoài vector.

**Bảng 4.3. Đối chiếu định nghĩa nguồn với triển khai đang được đánh giá.**

| Nội dung / mục nguồn | Định nghĩa trong phần 1–2 | Triển khai phần 3–4 và tác động |
| --- | --- | --- |
| Bộ dữ liệu, Chương 2 | 599 video, sáu hành động, cùng chủ đề vận động người; giữ cả cảnh kể cả đoạn người chưa vào/đã ra khỏi ảnh | Giữ toàn bộ video và sáu nhóm đặc trưng. Đoạn không thấy người vẫn thuộc thời lượng và có thể làm giảm tỷ lệ quan sát hợp lệ |
| A, Mục 3.3.1 | Dịch chuyển tâm vùng tham chiếu chuyển động | **Điều chỉnh khi hiện thực hóa:** hai chiều dịch chuyển tâm dùng tâm hộp bao (`bbox_center_displacement_mean_x/y_all_pairs`) để thống nhất với vùng đo đã ổn định theo thời gian. Khi hộp đổi kích thước hoặc bị cắt ở mép ảnh, kết quả có thể khác tâm vùng tham chiếu |
| B, Mục 3.3.2 | Với cặp thuộc tập hợp lệ chung, ô không có pixel người có năng lượng 0 do mẫu số `max(số pixel, 1)` | **Điều chỉnh khi hiện thực hóa:** ô rỗng bị đánh dấu thiếu và loại khỏi thống kê ô để không coi thiếu vùng người là phép đo năng lượng bằng 0. Trung bình năng lượng có thể lớn hơn cách giữ số 0; mỗi ô có số quan sát riêng |
| D, Mục 3.3.4 | Sáu hàng dùng cùng đoạn liên tục dài nhất của tập hợp lệ chung; nếu bằng độ dài, lấy đoạn sớm nhất | **Điều chỉnh khi hiện thực hóa:** tìm đoạn hợp lệ riêng cho từng hàng, kế thừa cờ ô B để dùng chuỗi quan sát liên tục của hàng đó. Sáu hàng có thể được tính trên các khoảng thời gian khác nhau |
| E, Mục 3.2.1 và 3.3.5 | Đoạn quy ước chung nhắc tập hợp lệ G cho A–E; phần riêng E mô tả tổng hợp trên các khung có vùng người hợp lệ | **Điểm cần làm rõ:** triển khai theo phần riêng E, duyệt đủ T khung có mặt nạ hợp lệ, độc lập với luồng quang học và không bỏ khung cuối |
| Mặt nạ, luồng quang học và thứ tự trường, Mục 3.2–3.3 | Chỉ định các đại lượng từ ảnh; chưa khóa đầy đủ thuật toán mặt nạ, tham số Farnebäck và mọi thứ tự trải phẳng nội bộ | Quy ước triển khai ở Bảng 4.1 và các bảng tên trường của từng nhóm; áp dụng cùng phiên bản cho kho và truy vấn |
| FPS và video mới, Mục 3.2.3 | Cần cùng thang thời gian khi so sánh; video ngắn/nội dung khác cần xử lý, đánh giá ở phần triển khai | Bổ sung bộ thích nghi truy vấn theo Mục 5.1 và thử nghiệm theo Mục 5.3. Đây là tiền xử lý đầu vào, không thêm nhóm đặc trưng |
| CSDL và độ tương đồng, Mục 3.5–3.6 | Ghép A–F theo thứ tự cố định, chưa chốt trọng số và thuật toán truy hồi | PostgreSQL, chuẩn hóa, HNSW và công thức Mục 5.2 là lựa chọn của phần triển khai; các ngưỡng chất lượng phải được công bố cùng kết quả |

Các kết quả trong báo cáo phản ánh **phiên bản triển khai với ba quyết định điều chỉnh kỹ thuật A/B/D nêu trên**: dùng tâm hộp ổn định, không biến vùng thiếu thành số 0 và giữ chuỗi hợp lệ riêng theo hàng. Chúng giúp phép đo nhất quán với cờ hợp lệ của hệ thống, đồng thời làm công thức triển khai khác công thức ở phần 1–2 tại các trường đã chỉ rõ. Nếu chọn đồng bộ hoàn toàn với công thức nguồn, cần tăng phiên bản bộ trích, trích lại các nhóm liên quan và đánh giá lại. Tài liệu kỹ thuật đi kèm *Đối chiếu đặc tả và trạng thái triển khai trích rút*, Mục “A: tâm hộp và tâm vùng tham chiếu” và “B và D: số 0 hợp lệ, ô thiếu và tập hợp G”, liệt kê chi tiết từng trường.

## 4.2 Kết quả trích xuất trên toàn bộ dữ liệu

Quá trình trích xuất được thực hiện trên toàn bộ 599 video KTH. Mỗi nhóm tạo 599 bản ghi; không ghi nhận định danh trùng, sai số chiều hay giá trị không hữu hạn. Lần trích lại trong cùng môi trường cho vector, cờ hợp lệ và thông tin chất lượng trùng với dữ liệu đã lưu. Tính ổn định này giúp đối chiếu các bước sau, nhưng không tự chứng minh đặc trưng đủ phân biệt mọi hành động.

**Bảng 4.4. Kết quả trích xuất đặc trưng trên toàn bộ 599 video.**

| Nhóm | Số chiều/video | Số bản ghi | Bản ghi lỗi | Thời gian trích toàn nhóm |
| --- | ---: | ---: | ---: | ---: |
| A | 16 | 599 | 0 | 677,850 s |
| B | 120 | 599 | 0 | 182,677 s |
| C | 24 | 599 | 0 | 175,047 s |
| D | 84 | 599 | 0 | 181,114 s |
| E | 48 | 599 | 0 | 51,249 s |
| F | 32 | 599 | 0 | 55,960 s |
| **Tổng hàng đặc trưng** | **324 chiều ghép/video** | **3.594** | **0** | — |

Nhóm A chạy một tiến trình; B–F dùng bốn tác vụ song song độc lập theo video. Thời gian trong bảng phản ánh cấu hình thực thi của từng nhóm. Sáu nhóm được lưu riêng do khác số chiều, thang đo và điều kiện hợp lệ. Khi cần biểu diễn thống nhất, hệ thống ghép theo thứ tự $[A_{16},B_{120},C_{24},D_{84},E_{48},F_{32}]$ thành vector 324 chiều. Trọng số tìm kiếm được gán theo nhóm, không theo số chiều.

## 4.3 Tổ chức và lưu trữ cơ sở dữ liệu

PostgreSQL quản lý danh mục video và dữ liệu đặc trưng; video gốc được lưu trong hệ thống tệp. Mỗi bản ghi đặc trưng gồm vector số thực, cờ hợp lệ dạng logic và thông tin chất lượng. Cách tổ chức này giảm dung lượng cơ sở dữ liệu mà vẫn giữ đủ dữ liệu cho truy vấn và kiểm tra chất lượng.

![Quan hệ giữa các bảng, khóa và các lớp truy cập dữ liệu](report-assets/section-3-4/database-structure.png)

**Hình 4.11. Quan hệ, lực lượng kết hợp và khóa của các bảng trong cơ sở dữ liệu đặc trưng.**

Quan hệ “1 : 6” giữa video và nhóm đặc trưng được kiểm tra trong quá trình nhập. Ràng buộc SQL xác nhận mã nhóm và số chiều từng hàng; bộ nhập còn kiểm tra đủ sáu nhóm cho mỗi video. Bảng quản lý phiên bản lược đồ theo dõi thay đổi cấu trúc, độc lập với vector nội dung.

Lược đồ gồm bảy bảng: `schema_migrations`, `catalogs`, `videos`, `feature_groups`, `active_catalog`, `search_group_vectors` và `search_runtime_config`. Các khóa chính, khóa ngoại và ràng buộc số chiều giúp ngăn bản ghi trùng, bản ghi mồ côi hoặc vector không đúng cấu trúc. Bảng `active_catalog` trỏ tới phiên bản kho đang phục vụ; việc nhập phiên bản mới và chuyển phiên bản được thực hiện trong cùng một giao dịch để bảo đảm tính nhất quán. Kho hiện tại chứa 599 video và 3.594 bản ghi đặc trưng.

**Bảng 4.5. Khóa và kiểu dữ liệu chính của lược đồ PostgreSQL.** Kiểu ghi theo migration đang dùng; khóa ngoại ghép giữ hàng đặc trưng trong đúng phiên bản kho.

| Bảng | Khóa chính (kiểu) | Cột dữ liệu tiêu biểu (kiểu) | Vai trò |
| --- | --- | --- | --- |
| `schema_migrations` | `version integer` | `applied_at timestamptz` | Theo dõi phiên bản lược đồ |
| `catalogs` | `catalog_id uuid` | `extractor_version text`, `profile_id text`, `profile_json jsonb` | Gắn tham số chuẩn hóa với phiên bản kho |
| `videos` | `(catalog_id uuid, video_id text)` | `frame_count integer`, `pair_count integer`, `fps double precision`, `height/width integer` | Danh mục và thuộc tính video |
| `feature_groups` | `(catalog_id uuid, video_id text, group_code text)` | `vector double precision[]`, `valid boolean[]`, `observation_count integer`, `observation_ratio double precision`, `quality_json jsonb` | Vector gốc, cờ hợp lệ và chất lượng; ràng buộc 16/120/24/84/48/32 chiều |
| `active_catalog` | `singleton boolean` | `catalog_id uuid` | Chỉ phiên bản kho đang phục vụ |
| `search_group_vectors` | `(catalog_id uuid, video_id text, group_code text)` | `ann_vector vector`, `valid_fraction real` | Bản float32 dẫn xuất cho sáu chỉ mục HNSW |
| `search_runtime_config` | `catalog_id uuid` | `candidate_limit integer`, `ef_search integer`, `top5_agreement double precision`, `recall_at_5 double precision` | Cấu hình và kết quả hiệu chỉnh truy vấn |

Ví dụ video boxing ở Mục 4.1 có 115 khung hình, 114 cặp, 25 FPS và ảnh 160 × 120; sáu bản ghi nhóm có kích thước lần lượt 16, 120, 24, 84, 48, 32. Ở nhóm D, 71/84 chiều có phép đo hợp lệ. Vector vẫn giữ 84 vị trí, còn cờ hợp lệ xác định các chiều được sử dụng khi so sánh.

Quá trình nhập kiểm tra sự đồng bộ của sáu tập đặc trưng về định danh và số chiều, rồi tạo phiên bản kho mới trong một giao dịch. Dữ liệu của 599 video và 3.594 bản ghi đặc trưng được nhập theo lô; phiên bản phục vụ chỉ được chuyển khi mọi ràng buộc toàn vẹn đều đạt. Giao dịch được hoàn tác nếu có bản ghi sai kích thước hoặc mất khóa ngoại. Sau nhập, vector gốc, cờ hợp lệ, thông tin chất lượng và tham số chuẩn hóa giữ nguyên. Phép tìm kiếm chính xác ngoại tuyến trên 599 truy vấn cũng cho cùng kết quả như nguồn trước nhập.

Mỗi phiên bản kho đi kèm bộ tham số chuẩn hóa gồm trung bình $\mu_{g,j}$, độ lệch chuẩn $\sigma_{g,j}$ của từng chiều hợp lệ và trung vị khoảng cách $m_g$ của từng nhóm. Các tham số được ước lượng từ vector trong kho đối chiếu. Với chiều $j$ của nhóm $g$, vector dẫn xuất đưa vào HNSW được tạo theo quy tắc sau rồi đổi sang float32:

$$
a_{g,j}(x)=
\begin{cases}
(x_{g,j}-\mu_{g,j})/\sigma_{g,j}, & \text{khi chiều }j\text{ đang hoạt động và hợp lệ ở }x,\
0, & \text{khi chiều }j\text{ thiếu hoặc không hoạt động.}
\end{cases}
$$

**Cơ chế lập chỉ mục và tìm kiếm hai pha.**

Chỉ video có nhóm vượt kiểm tra chất lượng mới có hàng trong `search_group_vectors`; truy vấn được biến đổi bằng cùng quy tắc. Chỉ mục HNSW dùng khoảng cách Euclid $\lVert a_g(q)-a_g(v)\rVert_2$ (`vector_l2_ops`) để **đề xuất ứng viên**. Khoảng cách này khác $d_g$ ở Mục 5.2: nó tính cả vị trí đã điền 0 và không chia cho số chiều hợp lệ chung. Sau khi hợp ID, hệ thống dùng vector gốc, cờ hợp lệ và thông tin chất lượng để chấm lại đúng công thức Mục 5.2; độ khớp Top 5 được kiểm chứng ở Mục 5.4.2. PostgreSQL đảm nhiệm lưu trữ bền vững, kiểm soát phiên bản và bảo đảm toàn vẹn dữ liệu.

Khóa chính và khóa ngoại dùng chỉ mục B-tree để định danh và kết nối bảng. Extension pgvector [9] cung cấp kiểu `vector` và sáu chỉ mục HNSW [7] trên các vector dẫn xuất theo từng nhóm A–F. Tìm kiếm chính xác trên toàn kho là phép đối chiếu ngoại tuyến trong Mục 5.4.2.

**Bảng 4.6. Công nghệ dùng trong bản triển khai và nhiệm vụ tương ứng.** Phiên bản thư viện Python là các bản khóa trong `requirements.txt`; PostgreSQL là phiên bản của môi trường đo ở Mục 5.4.

| Thành phần | Phiên bản/cấu hình | Nhiệm vụ |
| --- | --- | --- |
| Python | 3.11.9 ở lần đo PostgreSQL | Điều phối trích xuất, truy vấn và API |
| OpenCV [8] | `opencv-python-headless` 5.0.0.93 | Giải mã MP4, xử lý ảnh và luồng quang học Farnebäck |
| NumPy / SciPy | 2.4.6 / 1.17.1 | Mảng đặc trưng, thống kê, chuẩn hóa và phép so sánh |
| PostgreSQL | 16.16 trong Docker | Lưu phiên bản kho, ràng buộc và giao dịch |
| pgvector [9] | Extension `vector`; sáu chỉ mục HNSW, `vector_l2_ops` | Lấy ứng viên gần đúng theo từng nhóm; điểm cuối dùng vector gốc |
| psycopg | 3.x (`>=3.2,<4`) | Ghi/đọc dữ liệu và gửi truy vấn chỉ mục |

Việc trích toàn kho trong Bảng 4.4 là sáu lượt xuất độc lập: A chạy tuần tự, B–F mỗi nhóm dùng bốn tiến trình song song. Do đó thời gian của A không so trực tiếp với B–F theo số chiều, và tổng thời gian sáu hàng không phải độ trễ của một truy vấn MP4. Trong một lượt truy vấn mới, hàm trích kết hợp giải mã một lần và tạo A–F trên cùng video; Mục 5.4 tách thời gian xử lý MP4 khỏi thời gian tra cứu vector.

# CHƯƠNG 5. XÂY DỰNG HỆ THỐNG TÌM KIẾM VIDEO

## 5.1 Sơ đồ khối và quy trình xử lý

Hệ thống nhận MP4 mới hoặc mã video đã có trong kho. MP4 được giải mã và trích A–F bằng đúng phiên bản bộ trích của kho; mã video dùng bản đặc trưng đã lưu. Khi khởi tạo, ứng dụng nạp vector gốc, cờ hợp lệ, thông tin chất lượng và tham số chuẩn hóa của phiên bản kho đang phục vụ vào bộ nhớ. Vì vậy bước xếp hạng lại truy cập dữ liệu gốc trong RAM; PostgreSQL và pgvector phục vụ lấy ứng viên. Truy vấn không đủ chất lượng trả `insufficient_features`. Với mỗi nhóm đủ dùng, HNSW tìm tối đa $M=50$ video gần nhất và loại chính video truy vấn nếu nó thuộc kho. Hệ thống hợp ID, loại trùng, chấm lại ứng viên bằng công thức Mục 5.2 rồi trả tối đa năm video đạt ngưỡng. Nếu cả sáu nhóm đủ dùng, có tối đa $6M=300$ lượt ID trước khi loại trùng.

![Sơ đồ khối xây dựng kho, truy vấn HNSW và xếp hạng lại Top 5](report-assets/section-3-4/pipeline-hnsw.png)

**Hình 5.1. Sơ đồ khối xây dựng kho và thực thi truy vấn từ MP4 đến Top 5.** Nhánh trên tạo vector gốc và chỉ mục; nhánh dưới chỉ trích đặc trưng khi đầu vào là MP4 mới. Sau khi hợp ID, vector dẫn xuất HNSW không được dùng làm điểm cuối.

**Bảng 5.1. Giao diện dữ liệu và thứ tự thực thi của các khối.** $T$ là số khung hình; $d_g$ lần lượt bằng 16, 120, 24, 84, 48, 32. ID chỉ dùng để tra cứu hàng, không dùng làm đặc trưng.

| Bước/khối | Dữ liệu nhận | Dữ liệu chuyển tiếp | Xử lý chính |
| --- | --- | --- | --- |
| 1. Đầu vào | Byte MP4 hoặc `video_id: text` | Đường dẫn MP4 tạm hoặc khóa video đã lưu | Kiểm tra tệp/ID; truy vấn theo ID bỏ qua giải mã |
| 2. Tiền xử lý | MP4, FPS giải mã hợp lệ | $T$ ảnh xám ở 25 Hz, kích thước vừa trong 160 × 120; thông tin trước/sau chuẩn hóa; mặt nạ/hộp người, luồng quang học | Lấy mẫu theo thời gian, thu nhỏ giữ tỷ lệ, giữ toàn bộ thời lượng; phát hiện vùng người theo Mục 4.1.1 |
| 3. Trích A–F | Chuỗi ảnh và phép đo chuyển động, hoặc ID kho | Sáu `float64[d_g]`, sáu `bool[d_g]`, số/tỷ lệ quan sát và chất lượng | Tổng hợp mô tả; nhánh ID lấy bản đã lưu trong RAM |
| 4. Kiểm tra truy vấn | Vector, cờ và chất lượng | Danh sách nhóm $G_q$ đủ điều kiện hoặc `insufficient_features` | Yêu cầu ít nhất hai nhóm, trong đó có nhóm A–D |
| 5. Chuẩn hóa và HNSW | Nhóm trong $G_q$, $\mu_g,\sigma_g$ của kho | `float32[d_g]` dẫn xuất → tối đa $M$ `video_id` mỗi nhóm | Truy vấn sáu chỉ mục pgvector với $M=50$, `ef_search=200` |
| 6. Hợp ứng viên | Các danh sách ID theo nhóm | Tập ID duy nhất, tối đa $6M$ phần tử | Loại trùng và loại chính video truy vấn trong kho |
| 7. Chấm lại | ID ứng viên; vector/cờ gốc `float64` trong RAM; $m_g,w_g$ | $d_g$, $s_g$, $S$ và `support` cho từng ID | Lấy giao chiều hợp lệ, loại cặp thiếu bằng chứng theo Mục 5.2 |
| 8. Trả kết quả | Các ứng viên hợp lệ | Tối đa năm `{video_id, similarity, support, groups}` | Sắp xếp $S$ giảm dần; nếu không có ứng viên đạt ngưỡng, trả lý do |

**Thích nghi video mới.** Bộ đọc `query_video` nhận tốc độ nguồn $f_s>0$ và xử lý toàn bộ $N_s$ khung hình giải mã được. Khung đích thứ $j$ tại thời điểm $j/25$ lấy ảnh nguồn có chỉ số $\lfloor jf_s/25\rfloor$, với $0\le j/25<N_s/f_s$. Như vậy $N_q=\lceil25N_s/f_s\rceil$, độ dài biểu diễn sai khác dưới một khung đích (0,04 giây). FPS cao được bỏ bớt khung, FPS thấp giữ lại ảnh gần nhất; không nội suy chuyển động chưa quan sát. Ảnh lớn được thu nhỏ bằng trung bình diện tích, giữ tỷ lệ và vừa trong 160 × 120; ảnh nhỏ không phóng to. KTH 25 FPS, 160 × 120 đi qua bước này vẫn khớp từng pixel với bộ đọc xây kho.

Đầu vào không còn bị từ chối chỉ vì khác 25 FPS hoặc dài hơn video KTH. API nhận MP4 tối đa 128 MiB; cần giải mã được ít nhất hai khung nguồn và hai khung đích, FPS hữu hạn dương, kích thước ổn định. Không đặt số khung cố định cho một truy vấn. “Độ dài tùy chọn” ở đây là giữ toàn bộ thời lượng trong giới hạn tài nguyên, không bảo đảm mọi đoạn video đều đủ quan sát để tính A–F. Đồng hồ nguồn dùng FPS do OpenCV báo, giả định tốc độ khung hình cố định; video có FPS biến thiên chưa được kiểm chứng bằng timestamp từng khung hình. FPS chỉ điều khiển lấy mẫu; tên tệp, nhãn và mã người không đi vào vector hoặc điểm số.

## 5.2 Chuẩn hóa và tính độ tương đồng

Do các nhóm đặc trưng có thang đo khác nhau, mỗi chiều được chuẩn hóa z-score theo bộ tham số thống kê của kho đối chiếu:

$$
z_{g,j}(x)=\frac{x_{g,j}-\mu_{g,j}}{\sigma_{g,j}}.
$$

Gọi $J_g(q,v)$ là tập chiều đang hoạt động và hợp lệ đồng thời ở video truy vấn $q$ và video ứng viên $v$. Khoảng cách của nhóm $g$ và điểm tương đồng tương ứng được tính như sau:

$$
d_g(q,v)=\sqrt{\frac{1}{|J_g|}\sum_{j\in J_g}(z_{g,j}(q)-z_{g,j}(v))^2},
\qquad s_g(q,v)=2^{-d_g(q,v)/m_g}.
$$

Phép chia cho $|J_g|$ giúp khoảng cách không bị chi phối bởi số chiều của nhóm. Tham số $m_g$ là trung vị khoảng cách của các cặp video trong kho đối chiếu; vì vậy $d_g=0$ tương ứng $s_g=1$ và $d_g=m_g$ tương ứng $s_g=0,5$. Điểm $s_g$ phản ánh mức tương đồng tương đối trong kho.

Trọng số của sáu nhóm được chọn lần lượt là $w_A=0,16$, $w_B=0,32$, $w_C=0,16$, $w_D=0,24$, $w_E=0,04$ và $w_F=0,08$. Nhóm B và D được ưu tiên vì chứa nhiều thông tin về phân bố chuyển động và nhịp; nhóm E và F có trọng số thấp hơn do nhạy với ánh sáng, trang phục và nền. Với tập nhóm có thể so sánh $G(q,v)$, điểm tổng hợp được tính bởi:

$$
S(q,v)=\frac{\sum_{g\in G(q,v)}w_gs_g(q,v)}{\sum_{g\in G(q,v)}w_g}.
$$

Một nhóm được chấp nhận khi có ít nhất 25 quan sát, tỷ lệ quan sát từ 50% và đủ số chiều hợp lệ. Mỗi video cần tối thiểu hai nhóm sử dụng được, trong đó có ít nhất một nhóm chuyển động A–D. Đối với từng cặp video, tỷ lệ chiều hợp lệ chung của mỗi nhóm cần đạt 50% và mức hỗ trợ tổng thể đạt $\operatorname{support}\geq0,70$. Nếu một nhóm thiếu, điểm tổng được chuẩn hóa trên các nhóm thực sự so sánh được. Các điều kiện này bảo đảm lượng bằng chứng tối thiểu trước khi xếp hạng.

Cụ thể, một chiều trong bộ tham số chuẩn hóa chỉ được dùng khi có ít nhất hai quan sát và độ lệch chuẩn lớn hơn $10^{-8}$; nhóm cần ít nhất 25 quan sát với tỷ lệ ít nhất 50%. Gọi $Q_g$ là tập chiều hợp lệ của truy vấn trong bộ tham số này và $G_q$ là các nhóm truy vấn đủ dùng. Mức hỗ trợ của cặp được tính theo:

$$
\operatorname{support}(q,v)=
\frac{\sum_{g\in G(q,v)}w_g\,|J_g(q,v)|/|Q_g|}
{\sum_{g\in G_q}w_g}.
$$

Mẫu số gồm trọng số của mọi nhóm truy vấn đủ dùng, kể cả nhóm không thể so với ứng viên. Khi một nhóm không so được, mức hỗ trợ giảm còn điểm $S$ được chuẩn hóa trên các nhóm so được. Điểm $S$ mô tả độ gần trên phần đo được; mức hỗ trợ mô tả tỷ lệ bằng chứng còn lại.

Chuẩn hóa theo tổng trọng số nhóm so được có thể làm một ứng viên thiếu nhóm khó (chẳng hạn D) đạt điểm $S$ cao hơn ứng viên đủ sáu nhóm. Ngưỡng hỗ trợ 0,70 chỉ bảo đảm lượng bằng chứng tối thiểu, không phạt trực tiếp điểm của nhóm thiếu. Vì vậy cần xem đồng thời $S$, `support` và danh sách nhóm so được; đây là giới hạn của công thức hiện tại, không phải bằng chứng rằng ứng viên có hành động gần hơn.

Trọng số A–F xuất phát từ vai trò nội dung nêu ở Chương 3 và được đối chiếu với cấu hình sáu trọng số bằng nhau. Trong phép thử yêu cầu đủ sáu nhóm, cấu hình ưu tiên nội dung đạt Precision@5 **71,52%**, so với **68,95%** của cấu hình đều. Phép đánh giá ở Mục 5.4 cho phép dùng nhóm thiếu nếu vẫn đạt ngưỡng hỗ trợ.

## 5.3 Thử nghiệm truy vấn và kết quả trung gian

### 5.3.1 Truy vấn trong kho để kiểm tra từng bước

Video truy vấn `boxing/person01_boxing_d1.mp4` gồm 115 khung hình và 114 cặp chuyển động, đáp ứng điều kiện chất lượng của cả sáu nhóm. Sau khi loại chính video truy vấn, kho còn 598 video, trong đó 557 video vượt kiểm tra chất lượng; 556 video đạt thêm điều kiện so sánh cặp với truy vấn (số ứng viên đủ điều kiện của phép quét chính xác). Luồng HNSW kết hợp xếp hạng lại trả về Top 5 trùng với phép tìm kiếm chính xác trên cùng kho. Để thể hiện đủ đóng góp của A–F, Bảng 5.3 phân rã điểm của kết quả hạng hai `boxing/person06_boxing_d4.mp4`: $S=0,7369$, mức hỗ trợ **0,9696**.

**Bảng 5.2. Kết quả trung gian khi truy vấn `person01_boxing_d1.mp4` với $M=50$ và `ef_search=200`.** Tên video trong cột ví dụ là ứng viên đứng đầu theo khoảng cách L2 của từng chỉ mục, chưa phải xếp hạng cuối theo $S$.

| Bước | Số lượng | Ví dụ/kết quả |
| --- | ---: | --- |
| HNSW A | 50 ID | `person01_boxing_d3.mp4` đứng đầu nhóm A |
| HNSW B | 50 ID | `person01_boxing_d4.mp4` đứng đầu nhóm B |
| HNSW C | 50 ID | `person03_boxing_d2.mp4` đứng đầu nhóm C |
| HNSW D | 50 ID | `person20_boxing_d1.mp4` đứng đầu nhóm D |
| HNSW E | 50 ID | `person06_boxing_d4.mp4` đứng đầu nhóm E |
| HNSW F | 50 ID | `person15_boxing_d4.mp4` đứng đầu nhóm F |
| Hợp sáu danh sách và bỏ trùng | 146 ID | Từ 300 lượt ID; 154 lượt trùng được gộp |
| Kiểm tra cặp và `support ≥ 0,70` | 146 ID | Không ID nào bị loại ở bước này trong truy vấn minh họa |
| Chấm $S$ từ vector/cờ gốc và sắp xếp | 5 kết quả đầu | Hạng 1 `person01_boxing_d4.mp4`, $S=0,792402$; hạng 2 `person06_boxing_d4.mp4`, $S=0,736937$ |

HNSW không tạo một bảng điểm tổng hợp trước khi hợp ID: sáu thứ hạng L2 riêng chỉ đề xuất tập ứng viên. Vì vậy sự thay đổi cần quan sát là từ các ứng viên đứng đầu **theo từng nhóm** sang thứ hạng cuối sau khi tính $S$ và `support`. Số liệu từng nhóm và 146 ID được đối chiếu với tệp hiệu chỉnh `outputs/evaluation/hybrid-search-calibration.json`; số đủ điều kiện được tính lại bằng cùng bộ chấm điểm trên tập 146 ID. Giá trị thời gian của riêng truy vấn này không thay thế p95 của toàn bộ 599 truy vấn ở Mục 5.4.2.

Ở cặp minh họa, nhóm D có 62/71 chiều hợp lệ chung; A, B, C, E và F có đủ chiều hợp lệ. Vì vậy, mức hỗ trợ là $0,16+0,32+0,16+0,24\times(62/71)+0,04+0,08\approx0,9696$. Cả sáu nhóm tham gia điểm $S$ với tổng trọng số bằng 1.

**Bảng 5.3. Điểm thành phần của kết quả xếp hạng thứ hai, đủ sáu nhóm A–F.**

| Nhóm | Khoảng cách $d_g$ | Mốc kho $m_g$ | Điểm $s_g=2^{-d_g/m_g}$ | Đóng góp sau chuẩn trọng số |
| --- | ---: | ---: | ---: | ---: |
| A | 0,201323 | 1,160736 | 0,886723 | 0,141876 |
| B | 0,632979 | 1,385531 | 0,728576 | 0,233144 |
| C | 0,715270 | 1,262645 | 0,675260 | 0,108042 |
| D | 0,868751 | 1,298424 | 0,628907 | 0,150938 |
| E | 0,364783 | 1,296110 | 0,822767 | 0,032911 |
| F | 0,219413 | 1,142240 | 0,875337 | 0,070027 |
| **Tổng** |  |  |  | **0,736937** |

![Biểu đồ đóng góp A đến F vào điểm kết quả hạng hai](report-assets/section-3-4/rank2-score-contributions.png)

**Hình 5.2. Đóng góp của sáu nhóm vào điểm của video xếp hạng thứ hai.** Tổng điểm $S=0,7369$.

| Truy vấn | Hạng 1 | Hạng 2 |
| --- | --- | --- |
| ![Khung hình giữa của truy vấn](report-assets/section-3-4/query.png) | ![Khung hình giữa kết quả 1](report-assets/section-3-4/result-1.png) | ![Khung hình giữa kết quả 2](report-assets/section-3-4/result-2.png) |
| **Hạng 3** | **Hạng 4** | **Hạng 5** |
| ![Khung hình giữa kết quả 3](report-assets/section-3-4/result-3.png) | ![Khung hình giữa kết quả 4](report-assets/section-3-4/result-4.png) | ![Khung hình giữa kết quả 5](report-assets/section-3-4/result-5.png) |

**Hình 5.3. Khung hình đại diện của video truy vấn và năm kết quả đầu tiên.** Điểm xếp hạng được tính trên toàn bộ chuỗi; ảnh đại diện giúp quan sát kết quả. Truy vấn minh họa dùng phiên bản kho đang phục vụ, còn phép đánh giá chính xác ở Mục 5.4.1 tách người giữa truy vấn và kho đối chiếu.

**Bảng 5.4. Danh sách năm video có độ tương đồng cao nhất.**

| Hạng | Video trong kho | Điểm $S$ | Mức hỗ trợ | Nhóm so được |
| ---: | --- | ---: | ---: | --- |
| 1 | `boxing/person01_boxing_d4.mp4` | 0,792402 | 0,706667 | A, B, C, E, F |
| 2 | `boxing/person06_boxing_d4.mp4` | 0,736937 | 0,969577 | A–F |
| 3 | `boxing/person15_boxing_d4.mp4` | 0,726811 | 0,918873 | A–F |
| 4 | `boxing/person16_boxing_d4.mp4` | 0,726519 | 0,972958 | A–F |
| 5 | `boxing/person17_boxing_d4.mp4` | 0,721560 | 0,925634 | A–F |

Kết quả hạng 1 cùng người `person01` với truy vấn nhưng chỉ so được A, B, C, E, F. Vì nhóm D có trọng số 0,24 không so được, điểm $S=0,792402$ được chia cho tổng trọng số các nhóm còn lại; mức hỗ trợ chỉ **0,706667**, sát ngưỡng 0,70. Trong khi đó hạng 2 là người khác, đủ sáu nhóm và có $s_D=0,628907$, $S=0,736937$. Không thể suy rằng hạng 1 nhận dạng hành động tốt hơn chỉ từ hai điểm này: cùng người và thiếu nhóm D đều có thể ảnh hưởng thứ tự. Phép tách người ở Mục 5.4.1 mới là phép kiểm tra định lượng tránh trùng người giữa truy vấn và kho. Trong phép đổi tên tệp, cùng nội dung video được tải lên dưới tên khác và bản gốc đứng thứ nhất với điểm 1,0; điều đó cho thấy tên tệp không tham gia chấm điểm, nhưng chưa chứng minh khả năng tổng quát với video độc lập.

### 5.3.2 Thiết kế bộ thử video mới và độ dài khác nhau

Để kiểm tra trực tiếp Yêu cầu 4, hệ thống nhận **chín tệp MP4 qua HTTP**, cùng đường xử lý với thao tác tải lên của demo. Mọi yêu cầu HTTP đều đặt tên `query.mp4`; nguồn và mô tả kịch bản chỉ nằm trong bảng kê đánh giá, không được gửi vào bộ chấm điểm. Kho giữ nguyên 599 video, $M=50$, `ef_search=200`, không thêm các đoạn video thử vào CSDL và không điều chỉnh ngưỡng theo kết quả. Mỗi ca chạy ba lần, giải mã và trích lại từ đầu, thứ hạng và điểm khớp nhau giữa ba lần.

Hai loại bằng chứng được phân biệt:

- **Biến đổi có kiểm soát từ KTH:** bản sao đổi tên, cắt 10/30/50 khung đầu, nối năm lần thành 23 giây, và mã hóa 30 FPS cùng thời lượng. Chúng kiểm tra độ dài, FPS và tính độc lập với tên tệp; **không phải video quay độc lập**. Bản gốc vẫn nằm trong kho của phép tải lên, khác giao thức loại chính truy vấn ở Mục 5.3.1. Việc nối lặp chỉ để tạo tệp thử chuẩn; hệ thống không tự lặp video đầu vào.
- **Nội dung độc lập từ OpenCV [10]:** `vtest.avi` là cảnh giám sát có nhiều người đi bộ, lấy hai khoảng [10,12) và [10,30) giây, giữ toàn khung; `Megamind.avi` là cảnh hoạt hình đối thoại tại bàn ăn, ngoài sáu động tác KTH, dùng toàn bộ 270 khung. Các tệp nguồn, đoạn cắt và SHA-256 được lưu để tái lập. Hai đoạn đi bộ cùng một nguồn, không được coi là hai mẫu độc lập để suy luận thống kê.

**Bảng 5.5. Đầu vào và kết quả chín kịch bản.** $N_s\to N_q$ là số khung trước/sau thích nghi; $S_1\to S_5$ là điểm đầu/cuối Top 5, không phải xác suất. “A–F” nghĩa cả sáu nhóm truy vấn đủ điều kiện, không bảo đảm từng ứng viên đều so được sáu nhóm.

| Ca | Thời lượng nguồn | FPS nguồn | $N_s\to N_q$ | Nhóm đủ dùng | Kết quả | $S_1\to S_5$ |
| --- | ---: | ---: | ---: | --- | --- | --- |
| KTH đổi tên | 4,60 s | 25 | 115 → 115 | A–F | 5 video | 1,000000 → 0,726519 |
| KTH cắt 10 khung | 0,40 s | 25 | 10 → 10 | Không | `insufficient_features` | Không có điểm |
| KTH cắt 30 khung | 1,20 s | 25 | 30 → 30 | A–F | 5 video | 0,839819 → 0,717214 |
| KTH cắt 50 khung | 2,00 s | 25 | 50 → 50 | A–F | 5 video | 0,882407 → 0,725910 |
| KTH nối lặp năm lần | 23,00 s | 25 | 575 → 575 | A–F | 5 video | 0,926957 → 0,726813 |
| KTH đổi sang 30 FPS | 4,60 s | 30 | 138 → 115 | A–F | 5 video | 0,825078 → 0,703759 |
| Đi bộ độc lập, đoạn ngắn | 2,00 s | 10 | 20 → 50 | A, B, C, E, F | 5 video | 0,487842 → 0,475119 |
| Đi bộ độc lập, đoạn dài | 20,00 s | 10 | 200 → 500 | A, B, C, E, F | 5 video | 0,528103 → 0,521772 |
| Hoạt hình ngoài KTH | 11,261 s | 23,976 | 270 → 282 | A–F | 5 video | 0,656242 → 0,633447 |

Đoạn video 0,4 giây có mặt nạ hợp lệ ở toàn bộ 10 khung nhưng chỉ có 9 cặp chuyển động, ít hơn ngưỡng 25 quan sát. Từ chối xảy ra trước HNSW, không phải vì phát hiện nội dung mới. Đoạn video 1,2 giây có 29 cặp nên được phục vụ; nhóm D chỉ dùng các chiều thực sự quan sát được, không bù giả các độ trễ dài. Hai đoạn video 20 và 23 giây dài hơn video dài nhất trong kho (14,48 giây) vẫn được xử lý toàn bộ. Với bản 30 FPS, hạng 1 vẫn là video gốc nhưng $S$ giảm còn 0,825078 do thay đổi mẫu thời gian và tái nén; chuẩn hóa FPS không đồng nghĩa bảo toàn vector.

### 5.3.3 Video độc lập cùng chủ đề và ngoài sáu hành động

**Bảng 5.6. Toàn bộ Top 5 của ba truy vấn độc lập với kho.** Mỗi ô gồm tên tệp trong kho và điểm $S$, theo thứ tự giảm dần. Thư mục của video trùng với tên hành động trong tên tệp.

| Hạng | Đi bộ 2 giây | Đi bộ 20 giây | Hoạt hình ngoài KTH |
| ---: | --- | --- | --- |
| 1 | `person09_jogging_d4.mp4` — 0,487842 | `person02_walking_d4.mp4` — 0,528103 | `person22_boxing_d2.mp4` — 0,656242 |
| 2 | `person19_jogging_d4.mp4` — 0,478486 | `person13_boxing_d3.mp4` — 0,523813 | `person15_boxing_d2.mp4` — 0,646167 |
| 3 | `person02_walking_d4.mp4` — 0,478288 | `person18_boxing_d1.mp4` — 0,522751 | `person03_handclapping_d2.mp4` — 0,646154 |
| 4 | `person13_jogging_d4.mp4` — 0,477646 | `person08_walking_d4.mp4` — 0,521953 | `person22_walking_d2.mp4` — 0,639011 |
| 5 | `person12_walking_d4.mp4` — 0,475119 | `person21_walking_d4.mp4` — 0,521772 | `person05_handclapping_d2.mp4` — 0,633447 |

Với định nghĩa liên quan là cùng động tác walking, hai đoạn đi bộ đạt P@5 lần lượt **2/5 và 3/5**. Đây là mô tả hai ca từ cùng cảnh, chưa phải ước lượng độ chính xác tổng quát. Sau khi thu nhỏ 768 × 576 xuống 160 × 120, nhiều người nhỏ và nền thay đổi khác điều kiện KTH một người; bộ tách vùng không theo dõi danh tính từng người. Kết quả minh họa khả năng nhận tệp mới, đồng thời cho thấy giới hạn chất lượng của mô tả A–F khi đổi miền dữ liệu.

Video hoạt hình **không bị từ chối**: Top 5 có $S$ từ **0,633447 đến 0,656242**, thậm chí cao hơn hai đoạn đi bộ. Cả sáu nhóm vượt kiểm tra quan sát vì bộ trích đo được các vùng và biến đổi ảnh. Do đó không thể kết luận “nội dung ngoài KTH thì điểm luôn thấp” hoặc dùng `insufficient_features` làm nhãn ngoài miền. Hệ thống thực hiện tìm những video gần nhất trong kho, không phải phân loại hành động hay phát hiện lớp chưa biết. Với tiêu chí cùng hành động, năm kết quả này không xác nhận đúng nội dung đối thoại; muốn từ chối theo ngữ nghĩa cần tập hiệu chỉnh ngoài miền riêng, không đặt ngưỡng $S$ từ một đoạn video minh họa.

**Bảng 5.7. Quan sát và ứng viên trung gian của các ca mới.** Nhóm D còn phải có đủ chiều hợp lệ; đạt số quan sát không có nghĩa nhóm D đủ dùng.

| Ca | Quan sát A–D / số cặp | Quan sát E / số khung | Quan sát F / số cặp | Nhóm bị loại | Hợp ứng viên HNSW |
| --- | ---: | ---: | ---: | --- | ---: |
| KTH 0,4 s | 9 / 9 | 10 / 10 | 9 / 9 | A–F: dưới 25 quan sát | 0 |
| Đi bộ 2 s | 36 / 49 | 36 / 50 | 36 / 49 | D: thiếu chiều hợp lệ | 195 |
| Đi bộ 20 s | 279 / 499 | 279 / 500 | 279 / 499 | D: thiếu chiều hợp lệ | 211 |
| Hoạt hình 11,261 s | 264 / 281 | 266 / 282 | 267 / 281 | Không | 231 |

![Ảnh xám, mặt nạ, vùng đo và luồng quang học của các truy vấn mới](report-assets/section-3-4/query-scenarios.png)

**Hình 5.4. Ảnh trung gian của ca rất ngắn, hai ca đi bộ độc lập và ca ngoài KTH.** Mỗi hàng lấy cố định mẫu thứ tư trong sáu mốc thời gian của chính lần trích HTTP, không chọn riêng khung có mặt nạ đẹp. “Vùng được đo” là đầu ra thuật toán, không phải nhãn người đúng do con người gán.

Các giá trị đầy đủ, danh sách nhóm của từng cặp, `support`, thời gian ba lần và mã kiểm tra tệp có trong minh chứng JSON đi kèm `query-scenarios-results.json`. Lệnh tái lập và nguồn video nằm trong tài liệu kỹ thuật đi kèm *Thử nghiệm MP4 mới, thời lượng và nội dung ngoài KTH*, Mục “Tái lập”.

## 5.4 Đánh giá hệ thống

Hệ thống được đánh giá theo ba phạm vi. Năm lượt tách theo người dùng tìm kiếm chính xác để đo **độ chính xác của công thức chấm điểm và điều kiện chất lượng**. Trên phiên bản kho đang phục vụ, luồng HNSW được đối chiếu với tìm kiếm chính xác trên 599 video để đo **độ khớp kết quả và thời gian tra cứu**. Bộ chín kịch bản Mục 5.3 kiểm tra **đầu vào mới, thời lượng, FPS, nội dung ngoài KTH và độ trễ HTTP**. Vì giao thức và kho đối chiếu khác nhau, không chuyển chỉ số chất lượng hoặc độ khớp từ phép đo này sang phép đo khác.

### 5.4.1 Độ chính xác truy hồi trên năm lượt tách người

Công thức xếp hạng và bộ kiểm tra chất lượng được đánh giá bằng tìm kiếm chính xác trên năm lượt chia tập tách theo người: người trong tập truy vấn không xuất hiện trong kho đối chiếu của cùng lượt. Bộ tham số chuẩn hóa được ước lượng riêng từ kho đối chiếu. Kết quả liên quan là video cùng lớp hành động với truy vấn. Precision@5 là số video liên quan trong năm vị trí đầu chia cho 5; AP@5 cộng độ chính xác tại từng vị trí liên quan rồi chia cho 5; mAP@5 là trung bình AP@5 trên toàn bộ truy vấn. Truy vấn bị từ chối nhận 0 ở cả hai chỉ số.

**Bảng 5.8. Kết quả tìm kiếm chính xác theo từng lớp hành động khi tách theo người.**

| Hành động | Số truy vấn | Đủ năm kết quả | Precision@5 | mAP@5 |
| --- | ---: | ---: | ---: | ---: |
| boxing | 100 | 98 | 91,80% | 90,16% |
| handclapping | 99 | 91 | 83,03% | 81,52% |
| handwaving | 100 | 93 | 91,60% | 90,72% |
| jogging | 100 | 94 | 70,60% | 63,32% |
| running | 100 | 88 | 57,60% | 52,32% |
| walking | 100 | 94 | 86,00% | 83,44% |
| **Toàn bộ** | **599** | **558** | **80,10%** | **76,90%** |

Trong 599 truy vấn, có 558 truy vấn trả đủ năm kết quả, tương ứng **93,16%**; 41 truy vấn còn lại được bộ kiểm tra chất lượng từ chối do không đủ đặc trưng hợp lệ. Trên giao thức này, Precision@5 đạt **80,10%** và mAP@5 đạt **76,90%**.

![Biểu đồ Precision và mAP theo sáu hành động](report-assets/section-3-4/retrieval-by-action.png)

**Hình 5.5. Precision@5 và mAP@5 của phép tìm kiếm chính xác theo sáu lớp hành động.** Mỗi lớp gồm toàn bộ truy vấn, kể cả truy vấn bị từ chối; đường đứt biểu thị kỳ vọng Precision@5 của chọn ngẫu nhiên. Nhãn số trên biểu đồ dùng dấu chấm thập phân theo đầu ra trực quan hóa; Bảng 5.8 trình bày cùng giá trị bằng dấu phẩy.

Boxing, handwaving và walking đạt Precision@5 lần lượt **91,80%**, **91,60%** và **86,00%**. Jogging đạt **70,60%**, running đạt **57,60%**; hai lớp này có quỹ đạo và nhịp chuyển động gần nhau trên ảnh KTH. Bộ kiểm tra chất lượng trả đủ Top 5 cho 88/100 truy vấn running, so với 98/100 truy vấn boxing.

**Bảng 5.9. Ma trận nhầm lẫn Top 1 của phép tách người** (hàng: lớp truy vấn; cột: lớp video hạng 1). Cột “Từ chối” là truy vấn không có kết quả, không được tính thành dự đoán cho lớp khác. Ma trận được tính từ cùng 599 truy vấn và cùng công thức của Bảng 5.8.

| Truy vấn | Boxing | Handclapping | Handwaving | Jogging | Running | Walking | Từ chối |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Boxing | 94 | 2 | 2 | 0 | 0 | 0 | 2 |
| Handclapping | 0 | 89 | 2 | 0 | 0 | 0 | 8 |
| Handwaving | 1 | 2 | 90 | 0 | 0 | 0 | 7 |
| Jogging | 0 | 0 | 0 | 76 | 12 | 6 | 6 |
| Running | 0 | 0 | 0 | 19 | 68 | 1 | 12 |
| Walking | 0 | 0 | 0 | 2 | 0 | 92 | 6 |

Trong 41 truy vấn bị từ chối, boxing có 2, handclapping 8, handwaving 7, jogging 6, running 12 và walking 6. Khi áp điều kiện của từng lượt chia dữ liệu, cả 41 truy vấn đều không có nhóm A–F nào đủ điều kiện sử dụng, nên bị từ chối **trước pha so sánh với kho**. Đây là kết quả của kiểm tra chất lượng, không phải 41 ca bị nhầm lớp. Ở 88 truy vấn running có kết quả, Top 1 đúng 68 và nhầm sang jogging 19; chiều ngược lại, 12 truy vấn jogging bị xếp hạng nhất là running. Precision@5 của running thấp hơn tỷ lệ Top 1 đúng vì năm vị trí được tính riêng.

Phân tích thông tin quan sát cho cả 41 ca cho thấy, ở mỗi nhóm A–D và F, **11 ca có dưới 25 quan sát, 36 ca có tỷ lệ dưới 50%**; hai điều kiện có giao nhau nên không cộng thành tổng số ca. Nhóm E có 10 ca dưới 25 quan sát và 37 ca dưới 50%. Các ca lỗi phân bố ở d1: 11, d2: 19, d3: 11, d4: 0. Đây là thống kê trên các lỗi hiện có, không đủ để quy nguyên nhân cho mã cảnh. Ví dụ `person07_running_d1.mp4` dài 1,32 giây, có 24/32 cặp hợp lệ (75%) nhưng vẫn thiếu một quan sát so với ngưỡng. `person04_running_d2.mp4` dài 3,12 giây, có 29/77 cặp (37,66%): đủ số lượng nhưng thiếu tỷ lệ. Do đó lỗi không chỉ do thời lượng ngắn.

![Bốn mốc khung hình của ba video KTH bị từ chối](report-assets/section-3-4/quality-failures.png)

**Hình 5.6. Ba ví dụ bị từ chối, lấy bốn mốc trải đều trên toàn video.**

Ở hai video running, người chưa xuất hiện hoặc đã ra khỏi ảnh tại đầu/cuối; một mốc của `person04` chỉ còn một phần người ở mép ảnh. Mặt nạ ở mốc hợp lệ của video này còn dính bóng đổ. Với boxing `person16`, người vẫn nhìn thấy ở bốn mốc nhưng bộ tách đều không tạo vùng hợp lệ; không thể quy lỗi này thành “không có người”. Các ảnh cho thấy giới hạn của bộ tách dựa vào chuyển động/mức xám, bên cạnh giới hạn số quan sát.

Toàn bộ 41 bản ghi chất lượng và phân bố điều kiện vi phạm được lưu trong phụ lục phân tích lỗi `quality-failures.json`, tái lập bằng `scripts/analyze_query_failures.py` theo đúng năm lượt chia dữ liệu tách người. Cải thiện cần tập trung vào tách vùng và xử lý đoạn không thấy người; việc hạ ngưỡng quan sát phải được đánh giá lại trên cả ca đúng và ca sai, không chỉ trên các ca được cứu.

### 5.4.2 Hiệu năng và độ khớp của luồng tìm kiếm HNSW

Phép đo dùng **toàn bộ 599 video trong phiên bản kho đang phục vụ** làm truy vấn, loại chính video truy vấn khỏi kết quả. Với mỗi nhóm đủ điều kiện, chỉ mục HNSW lấy tối đa $M=50$ ứng viên với `ef_search=200`; hệ thống hợp định danh rồi xếp hạng lại bằng vector gốc. Kế hoạch thực thi xác nhận cả sáu nhóm dùng chỉ mục HNSW và phép đo không ghi nhận lỗi thiếu ứng viên. Có 558 truy vấn trả Top 5; 41 truy vấn được từ chối vì thiếu đặc trưng. Độ khớp Top 5 và Recall@5 được tính trên 558 truy vấn có kết quả đối chiếu.

**Bảng 5.10. Hiệu năng và độ khớp Top 5 của luồng HNSW trên phiên bản kho đang phục vụ.**

| $M$ | `ef_search` | Độ khớp Top 5 | Recall@5 trên 558 truy vấn | Tìm kiếm chính xác p95 | HNSW và xếp hạng lại p95 | Hợp ứng viên: trung vị / p95 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 50 | 200 | 100% | 100% | 5,441 ms | **25,809 ms** | 160 / 200 ID |

![So sánh p95 tìm kiếm chính xác và HNSW với xếp hạng lại](report-assets/section-3-4/exact-vs-hnsw-p95.png)

**Hình 5.7. Thời gian p95 của tìm kiếm chính xác và HNSW có xếp hạng lại trên cùng phiên bản kho, $M=50$ và `ef_search=200`.** Số liệu lấy từ cùng lần đo với Bảng 5.10; chỉ tính giai đoạn tra cứu sau khi đã có vector truy vấn.

Luồng HNSW đạt **100% độ khớp Top 5 và Recall@5** so với tìm kiếm chính xác trên cùng phiên bản kho và tập 558 truy vấn được phục vụ. Bảng 5.10 và Hình 5.7 cho thấy thời gian p95 để lấy ứng viên, hợp ID và xếp hạng lại sau khi đã có vector truy vấn là **25,809 ms**, so với **5,441 ms** của phép quét chính xác trên ma trận đã nạp vào RAM. Lần đo dùng Python 3.11.9/NumPy 2.4.6 trên Windows, PostgreSQL 16.16 trong Docker Desktop qua IPv4 loopback. Sáu tìm kiếm chỉ mục được ghép trong **một câu SQL `UNION ALL`**, sau đó ứng dụng hợp ID và chấm lại trong RAM. Chi phí SQL, truy cập chỉ mục và chuyển dữ liệu làm luồng HNSW chậm hơn quét 599 hàng ở quy mô này; số liệu hiện tại không chứng minh HNSW sẽ nhanh hơn khi kho tăng. Lần đo chạy tìm kiếm chính xác trước HNSW trên mỗi truy vấn, chưa đảo thứ tự hoặc kiểm soát làm nóng, nên chênh lệch thời gian còn chịu ảnh hưởng bộ nhớ đệm. Chỉ số p95 không gồm giải mã, trích đặc trưng, HTTP hoặc khởi tạo kết nối đầu tiên.

### 5.4.3 Thời gian đầu cuối của MP4 tải lên

Đo trên API local ngày 26/11/2026, máy Intel Core i7-1355U (12 CPU logic), RAM hệ điều hành nhận 15,68 GiB, Windows/Python 3.11.9, NumPy 2.4.6, OpenCV 5.0.0.93; PostgreSQL 16.16 chạy trong Docker Desktop. Catalog/bộ tham số đã được nạp trước, mỗi ca có ba yêu cầu HTTP tuần tự và luôn trích mới. Đồng hồ HTTP bắt đầu trước khi gửi bytes MP4, dừng sau khi nhận và đọc JSON gồm ảnh trung gian; không gồm chọn tệp hoặc render/phát video ở trình duyệt. Máy vẫn có ứng dụng nền, không cô lập tải CPU hoặc xóa bộ nhớ đệm hệ điều hành. Vì chỉ có ba lần mỗi ca, bảng báo trung vị và khoảng nhỏ nhất–lớn nhất, **không gọi là p95**. Thời gian giải mã bao gồm chuẩn hóa ảnh/FPS; thời gian trích bao gồm tạo minh chứng qua bộ ghi nhận trung gian. Thời gian từng pha lấy trung vị riêng nên tổng các cột trung vị không nhất thiết bằng trung vị HTTP.

**Bảng 5.11. Thời gian xử lý MP4, ba lần mỗi ca.** Đơn vị giây, riêng cột tìm kiếm là mili giây. Ca bị từ chối chỉ chạy kiểm tra chất lượng, không gọi HNSW.

| Ca | Giải mã/thích nghi | Trích A–F và ảnh | Tìm kiếm (ms) | HTTP trung vị | HTTP min–max |
| --- | ---: | ---: | ---: | ---: | --- |
| KTH đổi tên, 4,6 s | 0,067 | 6,899 | 21,870 | 7,029 | 6,878–7,053 |
| KTH 0,4 s | 0,031 | 0,684 | 0,108 | 0,767 | 0,708–0,828 |
| KTH 1,2 s | 0,038 | 1,967 | 20,950 | 2,095 | 2,039–2,179 |
| KTH 2 s | 0,044 | 3,115 | 19,295 | 3,223 | 3,058–3,514 |
| KTH nối lặp 23 s | 0,200 | 34,517 | 22,264 | 34,839 | 33,727–35,263 |
| KTH 30 FPS, 4,6 s | 0,043 | 3,470 | 18,749 | 3,582 | 3,429–3,785 |
| Đi bộ mới 2 s | 0,074 | 1,405 | 16,210 | 1,517 | 1,469–1,784 |
| Đi bộ mới 20 s | 0,877 | 23,449 | 24,254 | 24,379 | 18,123–25,341 |
| Hoạt hình 11,261 s | 1,323 | 16,273 | 15,324 | 17,271 | 12,152–23,425 |

Chi phí chủ yếu ở giải mã/trích và tạo ảnh, không phải tra cứu vài trăm vector. Con số **25,809 ms** ở Bảng 5.10 chỉ đo tra cứu sau khi có vector, không đại diện thời gian chờ tải lên. Hai tệp KTH dài 4,6 giây có thời gian khác nhau đáng kể trong phép đo này; vì đầu vào và tải nền đều khác, không thể kết luận 30 FPS làm hệ thống nhanh hơn. Truy vấn dài hiện giữ chuỗi xám trong RAM và sáu extractor còn lặp một phần phép tính chuyển động, nên thời gian/bộ nhớ tăng theo số khung hình; đây chưa phải xử lý theo luồng có tài nguyên cố định.

Về chất lượng, 80,10% P@5 chỉ áp dụng cho giao thức tách người KTH; độ khớp HNSW 100% chỉ được kiểm chứng trên các truy vấn catalog đã đo. Chín kịch bản bổ sung lấp phần thử nghiệm đầu vào mới, nhưng hai nguồn độc lập chưa đủ để hiệu chỉnh bộ phát hiện ngoài miền hoặc khẳng định chính xác trên mọi cảnh quay.

## 5.5 Hạn chế và hướng phát triển

Các giới hạn và hướng mở rộng từ hệ thống đã triển khai gồm:

- **Tách vùng người trên video phức tạp:** Bộ tách hiện dùng chuyển động và mức xám của ảnh KTH 160 × 120 với camera gần cố định. Có thể bổ sung mô hình phát hiện hoặc phân đoạn người để xử lý nền phức tạp và camera di động.
- **Phân biệt hành động có nhịp gần nhau:** Jogging và running có Precision@5 lần lượt 70,60% và 57,60% trong phép tách theo người. Có thể bổ sung đặc trưng về biên độ sải chân và phổ tần số của chuỗi chuyển động.
- **Hiệu chỉnh điểm khi thiếu nhóm:** Điểm $S$ có thể tăng khi nhóm D không so được dù mức hỗ trợ chỉ vừa qua 0,70. Cần so sánh các phương án phạt thiếu nhóm và kiểm tra ảnh hưởng lên thứ hạng trong giao thức tách người, trước khi thay công thức phục vụ.
- **Đầu vào và tài nguyên:** Đã nhận FPS khác 25 và xử lý toàn bộ thời lượng; vẫn cần kiểm chứng video có FPS biến thiên theo timestamp, codec khác và đoạn video dài hơn trong giới hạn bộ nhớ. Lặp khung từ nguồn FPS thấp không phục hồi nhịp chuyển động gốc. Khi kho tăng, cần đo lại HNSW thay vì suy rộng từ 599 video.
- **Top 5 và nội dung ngoài miền:** Ca rất ngắn không đủ quan sát vẫn không có năm kết quả; đây là phần chưa đáp ứng nếu hiểu Yêu cầu 4 là trả đủ năm cho mọi tệp giải mã được. Cổng chất lượng không nhận biết lớp mới. Ca hoạt hình có $S$ tới 0,656242 cho thấy không được tự gán ngưỡng từ chối nội dung lạ từ các điểm KTH.

## 5.6 Demo và đối chiếu toàn bộ yêu cầu

Demo dùng FastAPI và giao diện web với hai nguồn: chọn ID kho hoặc tải MP4 mới. Thẻ kết quả trả video phát qua WebM, điểm $S$, mức hỗ trợ và thời gian; thẻ trung gian có ảnh xám, mặt nạ, hộp đo, luồng quang học, vùng E 32 × 32 và sai khác F; thẻ đặc trưng trình bày 324 giá trị, cờ hợp lệ, z-score và đóng góp từng nhóm. Người trình bày có thể đổi mốc khung hình và tải JSON minh chứng.

**Bảng 5.12. Đối chiếu yêu cầu đề bài với bằng chứng.**

| Yêu cầu | Bằng chứng trong hệ thống/báo cáo | Phạm vi đã xác nhận |
| --- | --- | --- |
| 1. Ít nhất 500 video cùng chủ đề | 599 video KTH, sáu động tác; đặc tả dữ liệu và mô tả giống/khác ở Chương 2 | Đủ số lượng; chủ đề vận động người, khác nhịp, vùng hoạt động, dịch chuyển, người và bối cảnh |
| 2. Đặc trưng và giá trị thông tin | Sáu nhóm A–F, công thức ở Chương 3 và quy trình/ảnh Mục 4.1 | 324 chiều từ pixel và chuyển động, không dùng nhãn/tên tệp làm tín hiệu |
| 3. Trích toàn kho và CSDL | Mục 4.2–4.3; 3.594 hàng; lược đồ, bộ tham số, sáu chỉ mục HNSW và bộ chấm điểm | Kiểm tra đọc cơ sở dữ liệu khớp vector, cờ, chất lượng và bộ tham số của sáu tệp xuất cho toàn bộ 599 video |
| 4. Tệp mới, độ dài tùy chọn, nội dung có/chưa có | Mục 5.1 và 5.3.2–5.3.3; chín ca 0,4–23 s, 10–30 FPS | 8/9 ca trả đủ Top 5; 0,4 s bị từ chối; chưa đạt Top 5 vô điều kiện |
| 4.a. Sơ đồ và module | Hình 5.1, Bảng 5.1 và công thức Mục 5.2 | Có đầu vào, đầu ra và xử lý từng bước |
| 4.b. Kết quả trung gian | Bảng 5.2–5.3, 5.7; Hình 5.2–5.4; JSON đi kèm | Quan sát thật, ứng viên HNSW, điểm nhóm, support và ca thất bại |
| 4.c. Đánh giá | Mục 5.4: tách người, ma trận nhầm lẫn, HNSW/tìm kiếm chính xác và HTTP | Phân biệt độ chính xác truy hồi, độ khớp chỉ mục, tỷ lệ trả đủ kết quả và độ trễ |
| 5. Demo toàn hệ thống | Giao diện và hướng dẫn `docs/07-demo/demo-guide.md` | Đã kiểm thử trực tiếp trên Chrome: Top 5, giải thích điểm, ảnh ở hai mốc, tải MP4 mới, thông báo thiếu quan sát, điều khiển bàn phím, phát WebM và tải JSON |

Trình tự trình diễn: (1) chọn truy vấn boxing trong kho, xem Top 5 và giải thích một điểm; (2) xem ảnh trung gian ở ít nhất hai mốc; (3) tải bản KTH 30 FPS và đoạn video đi bộ 20 giây, chỉ metadata trước/sau; (4) tải hoạt hình để giải thích “gần nhất trong kho”; (5) tải đoạn video 0,4 giây để đọc lý do thiếu quan sát; (6) xuất JSON. Các tệp thử chuẩn được tái lập bằng `scripts/evaluate_query_scenarios.py` để minh họa đầy đủ các kịch bản đánh giá; ngoài ra giao diện vẫn hỗ trợ tải trực tiếp tệp MP4 mới bất kỳ trong quá trình vấn đáp.

Kiểm thử mã nguồn có 88 bài: 80 qua, 8 bỏ qua theo điều kiện tích hợp. Kiểm tra HTTP riêng xác nhận ca thành công/thiếu dữ liệu, 324 trường, sáu mốc ảnh, vector/cờ trích lại khớp cơ sở dữ liệu, đổi tên vẫn tìm bản gốc với $S=1$, WebM trả được và các ID/đường dẫn không hợp lệ bị từ chối. Ngày 26/11/2026, kiểm thử trực tiếp trên Chrome ở cửa sổ desktop 1536 × 912 xác nhận đủ sáu bước trình diễn: kết quả Top 5 và giải thích điểm; ảnh ở khung hình 0 và 67; truy vấn bằng KTH 30 FPS, đoạn video đi bộ 20 giây và hoạt hình; thông báo từ chối đoạn video 0,4 giây; tải báo cáo JSON. Phím Tab và Enter mở được phần giải thích; video kết quả WebM phát được. Bản xem trước MP4 gốc của các tệp thử tải lên không phát trong Chrome vì các tệp thử được mã hóa bằng `mp4v`, không thuộc nhóm mã hóa MP4 mà Chrome phát mặc định như H.264. OpenCV ở máy chủ vẫn giải mã, trích đặc trưng và trả kết quả; ảnh giải mã có thể xem ở thẻ trung gian, còn video kết quả được chuyển sang WebM để phát trong trình duyệt.

## 5.7 Kết luận

Đề tài đã xây dựng hệ thống tìm kiếm video theo nội dung, từ giải mã và xác định vùng người đến trích xuất sáu nhóm đặc trưng 324 chiều, lưu trữ và truy vấn trên PostgreSQL. Toàn bộ 599 video KTH tạo thành 3.594 bản ghi đặc trưng đúng cấu trúc, không có lỗi số chiều hoặc giá trị không hữu hạn. Luồng tìm kiếm dùng sáu chỉ mục HNSW để đề xuất ứng viên, sau đó xếp hạng lại bằng vector gốc, cờ hợp lệ, trọng số và ngưỡng hỗ trợ.

Trong năm lượt tách theo người, phép tìm kiếm chính xác đánh giá công thức chấm điểm đạt Precision@5 **80,10%**, mAP@5 **76,90%** và tỷ lệ trả đủ năm kết quả **93,16%**. Trên phiên bản kho đang phục vụ gồm 599 video, luồng HNSW đạt độ khớp Top 5 và Recall@5 **100%** so với tìm kiếm chính xác ở 558 truy vấn đủ đặc trưng. Thời gian p95 của riêng giai đoạn tra cứu và xếp hạng lại là **25,809 ms**.

Luồng MP4 mới đã nhận FPS khác 25 và thời lượng không cố định, với chín kịch bản có số đo HTTP và ảnh trung gian. Hai đoạn đi bộ độc lập trả đủ năm nhưng P@5 chỉ 2/5 và 3/5; hoạt hình ngoài KTH vẫn trả điểm tới 0,656242; đoạn video 0,4 giây bị từ chối vì thiếu quan sát. Những kết quả này xác định rõ phạm vi hệ thống: truy hồi có điều kiện theo mô tả ảnh/chuyển động, chưa bảo đảm đủ năm cho mọi đầu vào hoặc phát hiện đúng nội dung ngoài miền.

# TÀI LIỆU THAM KHẢO BỔ SUNG CHO CHƯƠNG 4–5

[5] C. Schüldt, I. Laptev và B. Caputo, “Recognizing Human Actions: A Local SVM Approach,” *Proceedings of ICPR*, 2004. https://www.cs.sfu.ca/~mori/courses/cmpt888/summer10/papers/schuldt_icpr04.pdf.

[6] N. Otsu, “A Threshold Selection Method from Gray-Level Histograms,” *IEEE Transactions on Systems, Man, and Cybernetics*, 9(1), tr. 62–66, 1979. https://ieeexplore.ieee.org/document/4310076.

[7] Y. A. Malkov và D. A. Yashunin, “Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs,” *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 42(4), tr. 824–836, 2020 (bản thảo arXiv gửi năm 2016, sửa năm 2018). https://arxiv.org/abs/1603.09320.

[8] OpenCV, *Optical Flow: Dense Optical Flow in OpenCV*, https://docs.opencv.org/4.x/d4/dee/tutorial_optical_flow.html (truy cập ngày 26/11/2026).

[9] pgvector, *Open-source vector similarity search for Postgres*, https://github.com/pgvector/pgvector (truy cập ngày 26/11/2026).

[10] OpenCV, *Sample data: vtest.avi and Megamind.avi*, https://github.com/opencv/opencv/tree/4.x/samples/data (tải ngày 26/11/2026; SHA-256 và đoạn dùng được ghi trong tài liệu *Thử nghiệm MP4 mới, thời lượng và nội dung ngoài KTH*).
