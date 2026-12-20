# Đánh giá và quyết định tích hợp source `csdldpt_update-main.zip`

> Báo cáo này ghi lại đợt đánh giá ZIP ban đầu. Sau đó dự án chuyển hoàn toàn sang
> [PostgreSQL](../04-database/postgres-runtime.md); các mô tả SQLite bên dưới chỉ
> thuộc source ngoài hoặc giai đoạn tích hợp cũ, không phải backend hiện hành.

Ngày đánh giá: 25/11/2026. SHA-256 của ZIP:
`AD5AFBF462A3A0EAF3BF68D73627BCE82025FE1A6DC181F6091C6C693A107913`.

## Source ngoài đã chạy được đến đâu

- 11/11 unit test qua trên Python 3.11.9, NumPy 2.4.6, OpenCV 5.0.0 và SciPy 1.17.1.
- SQLite có `integrity=ok`, đủ 599 video theo phân bố 100/99/100/100/100/100.
- CLI truy vấn catalog trả Top-5; web root, `/api/videos` và `/api/search` trả HTTP 200.
- Báo cáo kèm source xác minh ma trận `(599, 324)` hữu hạn, nhưng số chiều hợp lệ mỗi
  video dao động từ 252 đến 324. Jogging/running đều ở trạng thái partial.

Source chưa đáp ứng trọn đề bài vì chỉ nhận ID video đã có trong catalog, chưa nhận tệp
MP4 mới. Normalizer còn fit lại trên tập ứng viên của từng query, làm điểm giữa các query
khó so sánh và khác thiết kế profile cố định của dự án hiện tại.

## Ba phương án đã cân nhắc

1. **Chép nguyên source ngoài.** Nhanh để có giao diện nhưng thay extractor/schema A–F,
   làm mất test/tài liệu hiện tại và vẫn thiếu query file mới.
2. **Chỉ giữ code hiện tại.** Bảo toàn đặc trưng đã kiểm chứng nhưng ba entry point,
   database, search và API vẫn là khung.
3. **Tích hợp chọn lọc.** Giữ extractor hiện tại; áp dụng các mẫu tốt của source ngoài
   cho SQLite transaction, repository, exact NumPy ranking, media allowlist và web demo.

Phương án 3 được chọn.

## Bằng chứng cho quyết định

Báo cáo `outputs/evaluation/external-vs-current/report.md` đã chạy hai pipeline trên cùng
120 video, cross-person 5 fold:

| Chỉ số | Hiện tại | Source ngoài |
| --- | ---: | ---: |
| P@5 | 56,67% | 56,67% |
| Top-1 | 64,17% | 60,00% |
| mAP@5 | 51,65% | 52,64% |
| Pilot 12 video | 25,626 s | 62,904 s |

Khoảng tin cậy bootstrap của chênh lệch P@5/mAP@5 đều chứa 0; chưa có bằng chứng source
ngoài truy hồi tốt hơn. Code hiện tại nhanh hơn 2,455 lần và giữ người toàn thân tốt hơn
ở jogging/running. Vì vậy không thay extractor chỉ để lấy coverage D cao hơn với semantics
validity khác.

Trong code hiện tại, thử nghiệm held-out 599 query cho profile semantic đạt P@5 71,52%,
mAP@5 68,55% và phục vụ 500/599 query khi bắt buộc đủ sáu nhóm. Runtime mới dùng chính
trọng số có bằng chứng này; nếu không đủ ứng viên nghiêm ngặt, nó mới fallback sang nhóm
partial với support tối thiểu 70% và ghi rõ mode trong output.

## Phần được dùng và phần không dùng

Được dùng ở mức thiết kế: SQLite cục bộ, import nguyên tử, exact scan trong RAM, Top-5 có
chi tiết theo nhóm, endpoint phát video có allowlist và UI không phụ thuộc framework JS.

Không dùng: extractor PP-HumanSeg của source ngoài, schema vector ghép 324 làm bản ghi
chuẩn, normalizer fit theo từng query, lọc person trong production ranking, và giới hạn
chỉ truy vấn video đã index. Khi đánh giá, mô hình ONNX và database trong ZIP được đặt
cô lập dưới `tmp/external-review/`, không được sao vào source chính. Bản tạm này đã
được xóa trong đợt dọn dự án ngày 17/12/2026.

## Kết quả tích hợp

- `scripts/extract_features.py`: trích A–F cho một MP4 mới;
- `scripts/build_index.py`: xác minh sáu export, fit profile không nhãn và tạo SQLite;
- `scripts/run_search.py`: truy vấn bằng catalog ID hoặc file mới;
- `src/cbvr/api/main.py`: health, catalog search, upload search, media và UI;
- database thật: 599 video, 3.594 nhóm, `integrity=ok`;
- 57/57 test qua; CLI và HTTP đều được smoke-test bằng video thật.
