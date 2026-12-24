"""Lưu trữ ảnh chụp dữ liệu trong PostgreSQL, không có cơ sở dữ liệu nhúng dự phòng.

Mỗi lần nhập tạo một danh mục mới được quy ước là bất biến; việc công bố cập nhật
một con trỏ duy nhất trong cùng giao dịch. Các danh mục cũ được giữ lại để phục hồi.
"""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
import numpy as np
import psycopg
from psycopg.types.json import Jsonb

from cbvr.features.combined import GROUPS, GROUP_SIZES
from cbvr.retrieval.catalog import Catalog, GroupMatrix
from cbvr.retrieval.engine import QueryGroup, SearchEngine, SearchProfile, derived_group_vector

ROOT = Path(__file__).resolve().parents[3]
MIGRATIONS = tuple(sorted((ROOT / 'database' / 'migrations').glob('*.sql')))
IMPORT_LOCK = 731904271
SCHEMA_VERSION = 3
EXTRACTOR_VERSION = 'af-contract-v1'


class DatabaseUnavailable(RuntimeError):
    """Lỗi an toàn để công khai: không chứa mật khẩu, DSN hay nội dung hàng dữ liệu SQL."""


def database_url() -> str:
    load_dotenv(ROOT / '.env', override=False)
    value = os.environ.get('DATABASE_URL', '')
    if not value:
        raise DatabaseUnavailable('Set DATABASE_URL for PostgreSQL in .env or the environment.')
    return value


@contextmanager
def connection(dsn: str | None = None, *, readonly: bool = False):
    try:
        with psycopg.connect(dsn or database_url(), connect_timeout=5,
                             application_name='cbvr') as db:
            if readonly:
                db.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            db.execute("SET LOCAL statement_timeout = '60s'")
            db.execute("SET LOCAL lock_timeout = '10s'")
            yield db
    except psycopg.Error as error:
        raise DatabaseUnavailable(
            'PostgreSQL operation failed. Check service, DATABASE_URL, permissions and schema; '
            'run scripts/build_index.py to initialize the catalog.'
        ) from error


def apply_migrations(db) -> None:
    for migration in MIGRATIONS:
        db.execute(migration.read_text(encoding='utf-8'))


def _check_schema(db):
    versions = db.execute('SELECT version FROM cbvr.schema_migrations ORDER BY version').fetchall()
    if versions != [(version,) for version in range(1, SCHEMA_VERSION + 1)]:
        raise ValueError('Unsupported PostgreSQL schema version; use a compatible application.')


def _validate_catalog(catalog):
    # Kiểm tra lại các mảng NumPy có thể thay đổi ngay trước khi ghi.
    catalog.__post_init__()
    for group in GROUPS:
        matrix = catalog.groups[group]
        if matrix.valid.dtype != np.bool_:
            raise ValueError('Validity masks must be boolean')
        if len(matrix.quality) != len(catalog.video_ids):
            raise ValueError('Quality records do not align')
        if (not np.all(np.isfinite(matrix.counts)) or np.any(matrix.counts < 0)
                or np.any(matrix.counts != np.floor(matrix.counts))):
            raise ValueError('Observation counts must be nonnegative integers')
        if not np.all(np.isfinite(matrix.ratios)) or np.any((matrix.ratios < 0) | (matrix.ratios > 1)):
            raise ValueError('Observation ratios must be finite and between zero and one')


def write_database(dsn: str | None, catalog: Catalog, profile: SearchProfile,
                   *, overwrite: bool = False) -> str:
    """Công bố nguyên tử một ảnh chụp dữ liệu mới hoàn chỉnh, giữ lại các bản trước."""
    _validate_catalog(catalog)
    catalog_id = uuid4()
    with connection(dsn) as db:
        # Tuần tự hóa các tác vụ tạo dữ liệu, kể cả tạo lược đồ ban đầu; không áp dụng cho đọc thông thường.
        db.execute('SELECT pg_advisory_xact_lock(%s)', (IMPORT_LOCK,))
        apply_migrations(db)
        _check_schema(db)
        if db.execute('SELECT catalog_id FROM cbvr.active_catalog').fetchone() and not overwrite:
            raise FileExistsError('An active PostgreSQL catalog exists; use --force to publish a new version.')
        db.execute('INSERT INTO cbvr.catalogs '
                   '(catalog_id,video_count,extractor_version,profile_id,profile_json) VALUES (%s,%s,%s,%s,%s)',
                   (catalog_id, len(catalog.video_ids), EXTRACTOR_VERSION,
                    'semantic-exact-v1', Jsonb(profile.to_dict())))
        with db.cursor().copy('COPY cbvr.videos '
                             '(catalog_id,video_id,frame_count,pair_count,fps,height,width) FROM STDIN') as copy:
            for key, item in zip(catalog.video_ids, catalog.inputs, strict=True):
                copy.write_row((catalog_id, key, int(item['frame_count']), int(item['pair_count']),
                                float(item['fps']), int(item['height']), int(item['width'])))
        with db.cursor().copy('COPY cbvr.feature_groups '
                             '(catalog_id,video_id,group_code,dimension,vector,valid,'
                             'observation_count,observation_ratio,quality_json) FROM STDIN') as copy:
            for group in GROUPS:
                matrix = catalog.groups[group]
                for i, key in enumerate(catalog.video_ids):
                    copy.write_row((catalog_id, key, group, GROUP_SIZES[group],
                                    matrix.vectors[i].tolist(), matrix.valid[i].tolist(),
                                    int(matrix.counts[i]), float(matrix.ratios[i]), Jsonb(matrix.quality[i])))
        # Các hàng dẫn xuất có thể thay thế và chỉ chứa danh mục sắp được kích hoạt.
        # MVCC giữ các hàng cũ ở trạng thái có thể đọc cho đến khi giao dịch này được xác nhận.
        db.execute('DELETE FROM cbvr.search_group_vectors')
        engine = SearchEngine(catalog, profile)
        with db.cursor().copy('COPY cbvr.search_group_vectors '
                             '(catalog_id,video_id,group_code,ann_vector,valid_fraction) FROM STDIN') as copy:
            for group in GROUPS:
                active = profile.groups[group].active
                denominator = max(1, int(active.sum()))
                matrix = catalog.groups[group]
                for index, key in enumerate(catalog.video_ids):
                    if not engine._usable[group][index]:
                        continue
                    query = QueryGroup(matrix.vectors[index], matrix.valid[index],
                                       int(matrix.counts[index]), float(matrix.ratios[index]))
                    vector = derived_group_vector(query, profile.groups[group])
                    literal = '[' + ','.join(format(float(value), '.9g') for value in vector) + ']'
                    valid_fraction = float(matrix.valid[index, active].sum() / denominator)
                    copy.write_row((catalog_id, key, group, literal, valid_fraction))
        db.execute('INSERT INTO cbvr.search_runtime_config(catalog_id,candidate_limit,ef_search) '
                   'VALUES (%s,%s,%s)', (catalog_id, 50, 200))
        # Chỉ ảnh chụp dữ liệu đã ghi đầy đủ và kiểm tra hợp lệ mới được các lượt tải mới nhìn thấy.
        db.execute('INSERT INTO cbvr.active_catalog(singleton,catalog_id) VALUES (true,%s) '
                   'ON CONFLICT (singleton) DO UPDATE SET catalog_id=EXCLUDED.catalog_id', (catalog_id,))
    return str(catalog_id)


def _active(db):
    _check_schema(db)
    row = db.execute('SELECT c.catalog_id,c.video_count,c.extractor_version,c.profile_id,c.profile_json '
                     'FROM cbvr.catalogs c JOIN cbvr.active_catalog a USING(catalog_id)').fetchone()
    if row is None:
        raise ValueError('No active PostgreSQL catalog; run scripts/build_index.py.')
    if row[2] != EXTRACTOR_VERSION:
        raise ValueError('Active catalog uses an unsupported extractor version')
    return row[:2] + row[3:]


def _runtime_settings(db, catalog_id) -> dict[str, object]:
    row = db.execute(
        'SELECT candidate_limit,ef_search,evaluated_queries,top5_agreement,'
        'recall_at_5,exact_p95_ms,hybrid_p95_ms '
        'FROM cbvr.search_runtime_config WHERE catalog_id=%s', (catalog_id,)
    ).fetchone()
    if row is None:
        raise ValueError('Active catalog has no HNSW runtime configuration')
    return dict(zip(
        ('candidate_limit', 'ef_search', 'evaluated_queries',
         'top5_agreement', 'recall_at_5', 'exact_p95_ms', 'hybrid_p95_ms'), row
    )) | {'catalog_id': str(catalog_id), 'strategy': 'hnsw_rerank'}


def load_database(dsn: str | None = None, *, include_settings: bool = False):
    """Đọc một ảnh chụp dữ liệu nhất quán, có mảng và cấu hình từ cùng một lần tạo."""
    with connection(dsn, readonly=True) as db:
        catalog_id, expected_count, profile_id, payload = _active(db)
        videos = db.execute('SELECT video_id,frame_count,pair_count,fps,height,width '
                            'FROM cbvr.videos WHERE catalog_id=%s ORDER BY video_id COLLATE "C"',
                            (catalog_id,)).fetchall()
        rows = db.execute('SELECT video_id,group_code,dimension,vector,valid,'
                          'observation_count,observation_ratio,quality_json '
                          'FROM cbvr.feature_groups WHERE catalog_id=%s '
                          'ORDER BY group_code,video_id COLLATE "C"', (catalog_id,)).fetchall()
        settings = _runtime_settings(db, catalog_id) if include_settings else None
    if len(videos) != expected_count or len(rows) != expected_count * 6:
        raise ValueError('Incomplete PostgreSQL catalog snapshot')
    if profile_id != 'semantic-exact-v1' or payload.get('version') != profile_id:
        raise ValueError('Unsupported search profile')
    keys = tuple(row[0] for row in videos)
    inputs = tuple(dict(zip(('frame_count','pair_count','fps','height','width'), row[1:])) for row in videos)
    groups = {}
    for group in GROUPS:
        selected = [row for row in rows if row[1] == group]
        if tuple(row[0] for row in selected) != keys or any(row[2] != GROUP_SIZES[group] for row in selected):
            raise ValueError('Feature rows do not align with the video catalog')
        groups[group] = GroupMatrix(
            vectors=np.asarray([row[3] for row in selected], dtype=np.float64),
            valid=np.asarray([row[4] for row in selected], dtype=bool),
            counts=np.asarray([row[5] for row in selected], dtype=np.int32),
            ratios=np.asarray([row[6] for row in selected], dtype=np.float64),
            quality=tuple(row[7] for row in selected))
    catalog = Catalog(keys, inputs, groups)
    _validate_catalog(catalog)
    loaded = (catalog, SearchProfile.from_dict(payload))
    return (*loaded, settings) if include_settings else loaded


def database_summary(dsn: str | None = None) -> dict:
    with connection(dsn, readonly=True) as db:
        catalog_id, expected_count, profile_id, _ = _active(db)
        video_count = db.execute('SELECT count(*) FROM cbvr.videos WHERE catalog_id=%s', (catalog_id,)).fetchone()[0]
        groups = dict(db.execute('SELECT upper(group_code),count(*) FROM cbvr.feature_groups '
                                 'WHERE catalog_id=%s GROUP BY group_code ORDER BY group_code',
                                 (catalog_id,)).fetchall())
        if video_count != expected_count or any(groups.get(g.upper()) != expected_count for g in GROUPS):
            raise ValueError('Incomplete PostgreSQL catalog snapshot')
        runtime = db.execute('SELECT candidate_limit,ef_search '
                             'FROM cbvr.search_runtime_config WHERE catalog_id=%s',
                             (catalog_id,)).fetchone()
        if runtime is None:
            raise ValueError('Active catalog has no HNSW runtime configuration')
        ann_rows = db.execute('SELECT count(*) FROM cbvr.search_group_vectors '
                              'WHERE catalog_id=%s', (catalog_id,)).fetchone()[0]
        return {'backend': 'postgresql', 'catalog_id': str(catalog_id), 'schema_version': SCHEMA_VERSION,
                'videos': video_count, 'feature_rows': sum(groups.values()), 'groups': groups,
                'profile': profile_id,
                'catalog_versions': db.execute('SELECT count(*) FROM cbvr.catalogs').fetchone()[0],
                'search': {'strategy': 'hnsw_rerank', 'candidate_limit': runtime[0],
                           'ef_search': runtime[1], 'ann_rows': ann_rows}}


def search_runtime_settings(dsn: str | None = None) -> dict[str, object]:
    """Trả về các tham số truy xuất ứng viên HNSW cho danh mục đang hoạt động."""
    with connection(dsn, readonly=True) as db:
        catalog_id, _, _, _ = _active(db)
        return _runtime_settings(db, catalog_id)
