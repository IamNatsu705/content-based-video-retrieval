# Xem trực quan kết quả weighted similarity

> Đây là viewer log thí nghiệm cũ tại cổng 8001, không phải API truy vấn MP4 mới.
> Giao diện hệ thống hiện hành ở [demo guide](../07-demo/demo-guide.md), cổng 8000.

Ứng dụng cục bộ đọc **đúng log đã tính** ở `outputs/evaluation/weighted-similarity/query_results.jsonl` và `fold_profiles.json`. Nó không trích đặc trưng hay xếp hạng lại. Chạy từ thư mục gốc repo:

```powershell
python scripts/run_visual_demo.py
```

Mở `http://127.0.0.1:8001`. Cần có các thư viện trong `requirements.txt` và bộ video ở `data/raw/`. Nếu chưa có log, chạy `python scripts/evaluate_weighted_similarity.py` trước.

Module dùng app factory, không đọc log khi chỉ import helper. Nếu chạy trực tiếp
bằng Uvicorn, dùng `python -m uvicorn cbvr.api.visual_demo:create_app --factory --host 127.0.0.1 --port 8001`.
Muốn chia sẻ có mật khẩu phải dùng script ở dưới, không dùng factory mặc định.

- Chọn query trong danh sách hoặc lọc theo tên file, người, vận động. Bỏ chọn “Chỉ clip có Top-5” để xem cả 99 query bị từ chối vì không đủ sáu nhóm.
- Chuyển giữa bốn cấu hình để xem Top-5 thay đổi. Cấu hình khoảng cách thô xếp **điểm thấp hơn** trước; ba cấu hình chuẩn hóa xếp **điểm cao hơn** trước.
- Phát video truy vấn và từng kết quả. Mở “Xem 6 nhóm đặc trưng và phép tính” để kiểm tra khoảng cách `d`, khoảng cách chia trung vị gallery `u`, điểm nhóm `s`, trọng số `w`, phần đóng góp và tỷ lệ chiều hợp lệ chung. Ở cấu hình thô, tổng dùng `Σ(w·d)`; ba cấu hình còn lại dùng `Σ(w·s)`.
- Nút “Hiện nhãn thật” cho biết kết quả cùng hay khác nhãn vận động sau khi đã tự xem bằng mắt. Các kết quả luôn đến từ người khác người truy vấn theo cách chia trong log.
- Chọn “Tương tự”, “Khác” hoặc “Chưa chắc” cho từng cặp query–kết quả. Nhận xét lưu trong `localStorage` của trình duyệt và dùng chung giữa bốn cấu hình nếu cùng một cặp xuất hiện lại; bấm lại lựa chọn đang chọn để bỏ đánh giá. “Xuất nhận xét” tải JSON có đường dẫn hai clip, nhận xét, cấu hình/thứ hạng lúc đánh giá và thời điểm. Hãy xuất file trước khi xóa dữ liệu trình duyệt.

Video KTH có codec FMP4. Khi mở lần đầu, server chuyển **riêng clip đang xem** sang VP8/WebM bằng OpenCV và lưu tại `outputs/visual-demo/webm-cache/`; lần sau dùng lại cache. Thư mục này chỉ là sản phẩm tạm, có thể xóa khi đóng ứng dụng. Server chỉ phục vụ những đường dẫn video xuất hiện trong log, chạy trên `127.0.0.1` và không gửi dữ liệu ra ngoài.

Giới hạn: đây là giao diện xem **Top-5 đã tính** cho 599 query, không phải công cụ tải video mới hoặc chấm lại trọng số tùy ý. Điểm 0–1 là điểm tương đồng tương đối so với gallery, không phải xác suất cùng hành động.

## Chia sẻ tạm qua Radmin VPN

Radmin VPN tạo mạng ảo giữa các máy đã tham gia cùng mạng; [hướng dẫn chính thức](https://www.radmin-vpn.com/help/index.html) mô tả thao tác **Create network** trên máy chủ và **Join network** trên máy bạn. Không cần cài Radmin Server/cho phép điều khiển máy từ xa để xem trang web này.

1. Cả hai máy cài Radmin VPN và tham gia cùng mạng riêng. Ghi lại địa chỉ IPv4 của máy chạy ứng dụng trong cửa sổ Radmin hoặc phần `Ethernet adapter Radmin VPN` của `ipconfig`.
2. Trên máy chạy ứng dụng, từ thư mục gốc repo chạy (thay IP bằng IP Radmin hiện tại):

   ```powershell
   python scripts/run_visual_demo.py --host <IP-Radmin-may-chu> --port 8001
   ```

   Script chỉ bind vào **IP được chỉ định**, không bind mọi card mạng. Khi host khác loopback, script tự tạo mật khẩu dài cho phiên này và bật HTTP Basic Auth trên **toàn bộ trang, API và video**. Tên đăng nhập là `viewer`; mật khẩu in trong terminal. Có thể đặt trước qua biến môi trường `CBVR_DEMO_PASSWORD` (ít nhất 12 ký tự) nếu muốn giữ nguyên khi khởi động lại; không đặt mật khẩu trực tiếp trong URL hoặc tham số lệnh.
3. Gửi cho bạn **địa chỉ `http://<IP-Radmin>:8001`**, tên `viewer` và mật khẩu qua kênh riêng. Người bạn chỉ mở trình duyệt; không cần repo hoặc dataset. Thay placeholder bằng địa chỉ hiện tại của máy chủ, không chép IP của máy người viết tài liệu.
4. Nếu không vào được: xác nhận hai máy cùng mạng Radmin, dùng chức năng ping máy chủ trong Radmin, rồi kiểm tra Windows Firewall trên máy chủ. Chỉ mở TCP 8001 cho **IP Radmin của người bạn** và **IP Radmin của máy chủ**; không tắt firewall hoặc mở port trên router. Ví dụ trong PowerShell **Run as administrator** (thay hai IP):

   ```powershell
   New-NetFirewallRule -DisplayName 'CBVR Demo Radmin' -Direction Inbound -Action Allow -Protocol TCP -LocalAddress <IP-Radmin-may-chu> -LocalPort 8001 -RemoteAddress <IP-Radmin-cua-ban> -Profile Any
   ```

5. Kết thúc buổi xem, nhấn `Ctrl+C` ở terminal. Nếu đã tạo rule firewall, xóa đúng rule đó bằng `Remove-NetFirewallRule -DisplayName 'CBVR Demo Radmin'` trong PowerShell quản trị.

Radmin [công bố kết nối được mã hóa đầu cuối](https://www.radmin-vpn.com/security/). Cách này chỉ chia sẻ cho máy trong mạng Radmin, không phải một website công khai. Người trong cùng mạng có thể thử truy cập địa chỉ nên vẫn dùng mật khẩu ứng dụng. Nhận xét bằng mắt của mỗi người lưu trong trình duyệt **của chính họ**, không tự chuyển về máy chủ; hãy bảo họ dùng nút **Xuất nhận xét** nếu cần gửi kết quả cho bạn.
