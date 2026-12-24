"""Truy xuất ứng viên bằng HNSW trong PostgreSQL để xếp hạng lại chính xác theo A–F."""

from __future__ import annotations

from time import perf_counter
from typing import Any

import numpy as np
from psycopg import sql

from cbvr.features.combined import GROUPS, GROUP_SIZES
from cbvr.retrieval.catalog import Catalog, canonical_id
from cbvr.retrieval.engine import (
    CandidateRetrievalError,
    CandidateSelection,
    QueryGroup,
    SearchProfile,
    _basic_usable,
    derived_group_vector,
)
from .postgres_repository import DatabaseUnavailable, database_url


class PostgresHnswCandidateProvider:
    """Chạy sáu tìm kiếm sơ bộ có chỉ mục trong một lượt trao đổi với cơ sở dữ liệu.

    Bộ cung cấp duy trì một nhóm kết nối nhỏ vì mở kết nối PostgreSQL mới
    cho mỗi truy vấn video sẽ làm mất phần lớn lợi ích tăng tốc của ANN.
    """

    def __init__(
        self,
        *,
        catalog_id: str,
        catalog: Catalog,
        profile: SearchProfile,
        candidate_limit: int,
        ef_search: int,
        dsn: str | None = None,
        pool: Any | None = None,
    ) -> None:
        self.catalog_id = catalog_id
        self.profile = profile
        self.candidate_limit = int(candidate_limit)
        self.ef_search = int(ef_search)
        self.video_ids = catalog.video_ids
        self.index = {canonical_id(value): index for index, value in enumerate(self.video_ids)}
        self.usable = {
            group: _basic_usable(catalog.groups[group], profile.groups[group].active)
            for group in GROUPS
        }
        self.usable_counts = {group: int(mask.sum()) for group, mask in self.usable.items()}
        if pool is None:
            try:
                from psycopg_pool import ConnectionPool
            except ImportError as error:
                raise DatabaseUnavailable(
                    'HNSW mode requires psycopg_pool; install the project requirements.'
                ) from error
            pool = ConnectionPool(
                conninfo=dsn or database_url(),
                min_size=1,
                max_size=6,
                timeout=5,
                open=True,
                kwargs={'application_name': 'cbvr-hnsw'},
            )
        self.pool = pool

    def close(self) -> None:
        close = getattr(self.pool, 'close', None)
        if close is not None:
            close()

    def select(
        self,
        query: dict[str, QueryGroup],
        query_groups: tuple[str, ...],
        *,
        exclude_id: str | None,
    ) -> CandidateSelection:
        started = perf_counter()
        if not query_groups:
            return CandidateSelection(np.empty(0, dtype=np.int64), {}, 0.0,
                                      self.candidate_limit)

        excluded = None
        if exclude_id is not None:
            position = self.index.get(canonical_id(exclude_id))
            if position is not None:
                excluded = self.video_ids[position]

        clauses = []
        parameters: list[object] = []
        for group in query_groups:
            dimension = GROUP_SIZES[group]
            vector = derived_group_vector(query[group], self.profile.groups[group])
            literal = '[' + ','.join(format(float(value), '.9g') for value in vector) + ']'
            excluded_filter = sql.SQL('')
            if excluded is not None:
                excluded_filter = sql.SQL(' AND video_id <> %s')
            clauses.append(sql.SQL(
                '(SELECT video_id, {group}::text AS group_code '
                'FROM cbvr.search_group_vectors '
                'WHERE catalog_id = %s AND group_code = {group}{excluded} '
                'ORDER BY ann_vector::vector({dimension}) <-> %s::vector({dimension}) '
                'LIMIT %s)'
            ).format(
                group=sql.Literal(group),
                excluded=excluded_filter,
                dimension=sql.Literal(dimension),
            ))
            parameters.append(self.catalog_id)
            if excluded is not None:
                # Dùng ID đã lưu trong bộ lọc tùy chọn, không dùng dữ liệu người dùng nhập.
                parameters.append(excluded)
            parameters.extend((literal, self.candidate_limit))

        statement = sql.SQL(' UNION ALL ').join(clauses)
        excluded_position = self.index.get(canonical_id(excluded)) if excluded is not None else None
        available = {
            group: self.usable_counts[group] - int(
                excluded_position is not None and self.usable[group][excluded_position]
            )
            for group in query_groups
        }
        if not any(available.values()):
            return CandidateSelection(
                np.empty(0, dtype=np.int64), {group: 0 for group in query_groups},
                (perf_counter() - started) * 1000, self.candidate_limit,
            )
        try:
            with self.pool.connection() as db:
                db.execute("SELECT set_config('hnsw.ef_search', %s, true)",
                           (str(self.ef_search),))
                db.execute("SELECT set_config('hnsw.iterative_scan', 'strict_order', true)")
                db.execute("SELECT set_config('hnsw.max_scan_tuples', %s, true)",
                           (str(max(20000, len(self.video_ids) * 10)),))
                # Bảng dẫn xuất chỉ chứa danh mục đang hoạt động. Buộc dùng sáu
                # chỉ mục biểu thức ngay cả khi tập dữ liệu còn nhỏ.
                db.execute("SELECT set_config('enable_seqscan', 'off', true)")
                rows = db.execute(statement, parameters).fetchall()
        except CandidateRetrievalError:
            raise
        except Exception as error:
            raise CandidateRetrievalError('PostgreSQL HNSW candidate query failed') from error

        per_group = {group: 0 for group in query_groups}
        positions: set[int] = set()
        for video_id, group in rows:
            position = self.index.get(canonical_id(video_id))
            if position is None:
                raise CandidateRetrievalError('HNSW returned a video outside the loaded catalog')
            positions.add(position)
            per_group[group] += 1
        for group in query_groups:
            expected = min(self.candidate_limit, available.get(group, 0))
            if per_group[group] < expected:
                raise CandidateRetrievalError(
                    f'HNSW returned too few candidates for group {group.upper()}: '
                    f'{per_group[group]} of {expected}'
                )
        elapsed_ms = (perf_counter() - started) * 1000
        return CandidateSelection(
            np.asarray(sorted(positions), dtype=np.int64),
            per_group,
            elapsed_ms,
            self.candidate_limit,
        )
