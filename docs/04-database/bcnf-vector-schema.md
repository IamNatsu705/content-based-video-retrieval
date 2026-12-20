# Thiết kế CSDL BCNF cho truy hồi video bằng vector

> **Thiết kế đích, chưa triển khai đầy đủ.** Các bảng trong phần 2 không phải danh
> sách bảng hiện có. Xem [schema runtime bảy bảng](database-design.md) và migration
> 001/002/003 để viết SQL cho bản hiện tại. HNSW đã có; phân rã BCNF còn cần migration riêng.

Đây là thiết kế đích dễ mở rộng, giữ đúng phạm vi đề bài: video ngắn, sáu nhóm
đặc trưng A--F, nhận một video mới và trả Top-5. Nhãn hành động chỉ dùng để đánh
giá, không tham gia tính điểm hay lọc kết quả.

## 1. Ba loại dữ liệu cần tách riêng

1. **Dữ liệu gốc:** video và sáu vector A--F đã trích xuất.
2. **Cấu hình tìm kiếm:** mean, scale, chiều hoạt động, trọng số và ngưỡng.
3. **Dữ liệu dẫn xuất tăng tốc:** sáu vector ANN A--F, có thể dựng lại mà không
   phải giải mã lại video.

Tách ba loại giúp đổi chuẩn hóa, trọng số hoặc chỉ mục mà vẫn giữ vector gốc và
khả năng chấm lại chính xác.

## 2. Lược đồ quan hệ

```text
videos 1--N feature_sets 1--6 feature_group_values N--1 feature_group_definitions
                     |
                     +--N catalog_items N--1 catalogs N--1 search_profiles
                                                 |               |
                                                 |               +--6 search_profile_groups
                                                 |
                                                 +--N search_group_vectors

active_catalog --1 catalogs
extractor_versions --N feature_sets
```

### `videos`: định danh nội dung video

```sql
CREATE TABLE cbvr.videos (
    video_id uuid PRIMARY KEY,
    content_sha256 char(64) NOT NULL UNIQUE,
    storage_path text NOT NULL UNIQUE,
    frame_count integer NOT NULL CHECK (frame_count >= 2),
    fps double precision NOT NULL CHECK (fps > 0),
    height integer NOT NULL CHECK (height > 0),
    width integer NOT NULL CHECK (width > 0),
    created_at timestamptz NOT NULL DEFAULT now()
);
```

`video_id` là khóa kỹ thuật ổn định. SHA-256 nhận ra cùng byte video dù đổi tên.
`storage_path` là vị trí hiện tại, không phải đặc trưng và không được xếp hạng.

### `extractor_versions`: phiên bản phép trích

```sql
CREATE TABLE cbvr.extractor_versions (
    extractor_id text PRIMARY KEY,
    contract_version text NOT NULL,
    code_sha256 char(64) NOT NULL,
    config_sha256 char(64) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (contract_version, code_sha256, config_sha256)
);
```

Hai hash phân biệt chính xác code và cấu hình đã tạo vector; một tên phiên bản
chung chung không đủ để tái lập kết quả.

### `feature_group_definitions`: định nghĩa A--F

```sql
CREATE TABLE cbvr.feature_group_definitions (
    group_code char(1) PRIMARY KEY CHECK (group_code BETWEEN 'a' AND 'f'),
    dimension smallint NOT NULL UNIQUE CHECK (dimension > 0),
    title text NOT NULL UNIQUE
);
```

Sáu dòng cố định là A16, B120, C24, D84, E48, F32. Đưa `dimension` về đây loại
bỏ phụ thuộc hàm `group_code -> dimension` đang bị lặp ở mọi video.

### `feature_sets`: một lần trích hoàn chỉnh của một video

```sql
CREATE TABLE cbvr.feature_sets (
    feature_set_id uuid PRIMARY KEY,
    video_id uuid NOT NULL REFERENCES cbvr.videos(video_id),
    extractor_id text NOT NULL REFERENCES cbvr.extractor_versions(extractor_id),
    extracted_at timestamptz NOT NULL DEFAULT now(),
    status text NOT NULL CHECK (status IN ('ready', 'rejected')),
    UNIQUE (video_id, extractor_id)
);
```

Đổi extractor tạo feature set mới, không ghi đè kết quả cũ.

### `feature_group_values`: vector gốc và chất lượng

```sql
CREATE TABLE cbvr.feature_group_values (
    feature_set_id uuid NOT NULL REFERENCES cbvr.feature_sets(feature_set_id),
    group_code char(1) NOT NULL REFERENCES cbvr.feature_group_definitions(group_code),
    vector double precision[] NOT NULL,
    valid boolean[] NOT NULL,
    observation_count integer NOT NULL CHECK (observation_count >= 0),
    observation_ratio double precision NOT NULL
        CHECK (observation_ratio BETWEEN 0 AND 1),
    quality_json jsonb NOT NULL CHECK (jsonb_typeof(quality_json) = 'object'),
    PRIMARY KEY (feature_set_id, group_code),
    CHECK (cardinality(vector) = cardinality(valid)),
    CHECK (array_position(vector, NULL) IS NULL),
    CHECK (array_position(valid, NULL) IS NULL)
);
```

Importer đối chiếu cardinality với dimension trong bảng định nghĩa. Float64 array
và mask là dữ liệu gốc để chấm chính xác; không thay chúng bằng vector ANN.

### `search_profiles` và tham số từng nhóm

```sql
CREATE TABLE cbvr.search_profiles (
    profile_id uuid PRIMARY KEY,
    extractor_id text NOT NULL REFERENCES cbvr.extractor_versions(extractor_id),
    profile_version text NOT NULL,
    calibration_seed integer NOT NULL,
    min_observations integer NOT NULL CHECK (min_observations > 0),
    min_observation_ratio double precision NOT NULL
        CHECK (min_observation_ratio BETWEEN 0 AND 1),
    min_active_fraction double precision NOT NULL
        CHECK (min_active_fraction BETWEEN 0 AND 1),
    min_common_fraction double precision NOT NULL
        CHECK (min_common_fraction BETWEEN 0 AND 1),
    min_support double precision NOT NULL CHECK (min_support BETWEEN 0 AND 1),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE cbvr.search_profile_groups (
    profile_id uuid NOT NULL REFERENCES cbvr.search_profiles(profile_id),
    group_code char(1) NOT NULL REFERENCES cbvr.feature_group_definitions(group_code),
    weight double precision NOT NULL CHECK (weight > 0),
    mean double precision[] NOT NULL,
    scale double precision[] NOT NULL,
    active boolean[] NOT NULL,
    distance_scale double precision NOT NULL CHECK (distance_scale > 0),
    PRIMARY KEY (profile_id, group_code),
    CHECK (cardinality(mean) = cardinality(scale)),
    CHECK (cardinality(mean) = cardinality(active))
);
```

Mỗi nhóm là một hàng nên có thể xem mean, scale, weight và khoảng cách trung gian
bằng SQL thay vì phải giải nghĩa một JSON profile lớn.

### `catalogs`, thành viên và catalog đang hoạt động

```sql
CREATE TABLE cbvr.catalogs (
    catalog_id uuid PRIMARY KEY,
    profile_id uuid NOT NULL REFERENCES cbvr.search_profiles(profile_id),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE cbvr.catalog_items (
    catalog_id uuid NOT NULL REFERENCES cbvr.catalogs(catalog_id),
    feature_set_id uuid NOT NULL REFERENCES cbvr.feature_sets(feature_set_id),
    PRIMARY KEY (catalog_id, feature_set_id)
);

CREATE TABLE cbvr.active_catalog (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    catalog_id uuid NOT NULL REFERENCES cbvr.catalogs(catalog_id)
);
```

`catalog_items` chỉ biểu diễn quan hệ thành viên nên không chứa thuộc tính thừa.
Builder phải kiểm tra mọi feature set trong catalog dùng cùng `extractor_id` với
profile; đây là quy tắc liên bảng được kiểm tra trước transaction công bố.
Catalog bất biến: kiểm tra đủ rồi mới đổi `active_catalog` trong một transaction.

### `search_group_vectors`: sáu không gian dẫn xuất cho ANN

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE cbvr.search_group_vectors (
    catalog_id uuid NOT NULL,
    feature_set_id uuid NOT NULL,
    group_code char(1) NOT NULL REFERENCES cbvr.feature_group_definitions(group_code),
    ann_vector vector NOT NULL,
    valid_fraction real NOT NULL CHECK (valid_fraction BETWEEN 0 AND 1),
    PRIMARY KEY (catalog_id, feature_set_id, group_code),
    FOREIGN KEY (catalog_id, feature_set_id)
        REFERENCES cbvr.catalog_items(catalog_id, feature_set_id)
);
```

ANN vector được tạo từ z-score của đúng nhóm. Chiều thiếu chỉ được điền 0 ở bản
dẫn xuất này; vector/mask gốc vẫn dùng cho điểm cuối. Sáu partial index dùng cast
đúng kích thước A16, B120, C24, D84, E48 và F32, ví dụ:

```sql
CREATE INDEX search_group_vectors_b_hnsw
ON cbvr.search_group_vectors
USING hnsw ((ann_vector::vector(120)) vector_l2_ops)
WHERE group_code = 'b';
```

Runtime hiện chỉ giữ vector dẫn xuất của catalog active nên index không bị snapshot
cũ làm tăng kích thước. Snapshot vector/mask gốc vẫn được giữ để phục hồi;
muốn phục vụ lại catalog cũ phải dựng lại vector ANN của catalog đó.

### `search_runtime_config`: tham số và số đo

Mỗi catalog có tối đa một hàng lưu `candidate_limit`, `ef_search`, số
query đánh giá, Top-5 agreement, Recall@5 và p95 exact/hybrid. Khóa `catalog_id`
xác định toàn bộ cấu hình; các thử nghiệm khác nằm trong artifact
JSON chứ không lặp thành nhiều cột. Catalog mới mặc định `M=50`, `ef_search=200`.

## 3. Kiểm tra BCNF

| Quan hệ | Phụ thuộc hàm không tầm thường | Định thức |
| --- | --- | --- |
| videos | `video_id -> metadata`; SHA/path cũng xác định video | các khóa ứng viên |
| extractor_versions | `extractor_id -> contract,code,config` | khóa |
| feature_group_definitions | `group_code -> dimension,title` | khóa |
| feature_sets | `feature_set_id -> video,extractor,status`; `(video,extractor) -> feature_set_id` | các khóa ứng viên |
| feature_group_values | `(feature_set_id,group_code) -> vector,mask,quality` | khóa |
| search_profiles | `profile_id -> extractor,thresholds` | khóa |
| search_profile_groups | `(profile_id,group_code) -> tham số nhóm` | khóa |
| catalogs | `catalog_id -> profile` | khóa |
| catalog_items | không có thuộc tính không khóa | -- |
| search_group_vectors | `(catalog_id,feature_set_id,group_code) -> vector,coverage` | khóa |
| search_runtime_config | `catalog_id -> tham số,số đo` | khóa |

Mọi định thức của phụ thuộc không tầm thường đều là siêu khóa, nên các quan hệ
đạt BCNF theo tập phụ thuộc đã công bố.

## 4. Chỉ mục và lý do lựa chọn

### B-tree

PK/UNIQUE tạo B-tree cho SHA-256, video, feature set và thành viên catalog. B-tree
phù hợp so sánh bằng, sắp xếp và JOIN; nó không đo độ gần trong sáu không gian vector.

```sql
CREATE INDEX catalog_items_feature_idx
ON cbvr.catalog_items(feature_set_id, catalog_id);
```

### Không chọn KD-tree

KD-tree trực quan ở hai hoặc ba chiều nhưng phân hoạch kém ở 324 chiều. Khoảng
cách hiện tại còn bỏ chiều thiếu theo từng cặp, nên không thể dùng KD-tree rồi
tuyên bố kết quả chính xác.

### HNSW lấy ứng viên, công thức A--F chấm lại

HNSW là đồ thị phân cấp, không thay công thức hiện tại:

```text
query A--F
  -> HNSW lấy M ứng viên trong từng nhóm dùng được
  -> hợp và loại trùng ID ứng viên
  -> đọc sáu vector gốc và mask
  -> quality gate
  -> tính d_g, s_g và tổng trọng số chính xác
  -> Top-5
```

Với 599 video, `M=50` đạt Recall@5 và Top-5 agreement 100% nhưng p95 hybrid
25,542 ms, chậm hơn p95 exact 5,925 ms. Vì vậy catalog hiện dùng exact. Bộ hiệu
chỉnh chỉ bật HNSW khi Top-5 giống 100% và p95 giảm ít nhất 10%.

## 5. Video cùng loại nhưng hoàn toàn mới

### Chỉ dùng làm truy vấn

1. Tính SHA-256; nếu trùng video đã có thì dùng lại feature set.
2. Nếu chưa có, trích A--F vào bộ nhớ bằng đúng extractor của catalog active.
3. Kiểm tra count, ratio và mask; không dùng tên file hay nhãn hành động.
4. Chuẩn hóa bằng profile đã lưu, không fit lại profile với query.
5. Dùng ANN lấy ứng viên rồi chấm chính xác bằng A--F và mask.
6. Trả Top-5 cùng điểm nhóm, support và lý do nhóm bị loại.

Video mới vẫn được tìm nhờ vị trí vector trong không gian đặc trưng. Hệ thống
không cần biết trước video thuộc lớp nào.

### Thêm video vào kho lâu dài

1. Ghi video, feature set và đúng sáu nhóm; lỗi thì không công bố.
2. Tạo catalog mới gồm catalog cũ cộng feature set mới; không sửa catalog cũ.
3. Bình thường giữ profile cũ và tạo thêm ANN vector để tránh dựng lại toàn bộ.
4. Khi dữ liệu tăng đủ lớn hoặc phân phối thay đổi, fit profile mới theo lô, dựng
   lại mọi ANN vector, đo exact/ANN rồi mới đổi active catalog.

Cách này tránh đưa query vào mean/std và tránh một upload làm đổi toàn bộ thứ
hạng mà chưa có kiểm chứng.

## 6. Thứ tự triển khai an toàn

Schema runtime hiện tại là bản tối giản đã kiểm chứng với 599 video. Sáu HNSW,
chấm lại vector gốc và bảng cấu hình hiệu chỉnh có trong migration 002/003.
Các bước chuẩn hóa định danh/profile còn lại là đích migration tiếp theo:

1. Chuẩn hóa group definition và search profile, giữ công thức điểm hiện có.
2. Tách video, feature set và catalog membership; đối chiếu Top-5 cũ--mới.
3. Giữ sáu search vector dẫn xuất và dựng lại trong transaction công bố catalog.
4. Chạy lại hiệu chỉnh HNSW khi dữ liệu tăng; vẫn exact-rerank trước khi trả kết quả.
