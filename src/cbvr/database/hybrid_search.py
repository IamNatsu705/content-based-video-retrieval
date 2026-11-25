"""PostgreSQL HNSW candidate retrieval for exact A--F reranking."""

from __future__ import annotations

from time import perf_counter
from typing import Any

import numpy as np
from psycopg import sql

from cbvr.features.combined import GROUP_SIZES
from cbvr.retrieval.catalog import canonical_id
from cbvr.retrieval.engine import (
    CandidateRetrievalError,
    CandidateSelection,
    QueryGroup,
    SearchProfile,
    derived_group_vector,
)
from .postgres_repository import DatabaseUnavailable, database_url


class PostgresHnswCandidateProvider:
    """Run six indexed coarse searches in one database round trip.

    The provider owns a small connection pool because opening a PostgreSQL
    connection for every video query would erase much of the ANN speedup.
    """

    def __init__(
        self,
        *,
        catalog_id: str,
        video_ids: tuple[str, ...],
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
        self.video_ids = video_ids
        self.index = {canonical_id(value): index for index, value in enumerate(video_ids)}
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
                # Use the stored ID, not user input, in the optional filter.
                parameters.append(excluded)
            parameters.extend((literal, self.candidate_limit))

        statement = sql.SQL(' UNION ALL ').join(clauses)
        try:
            with self.pool.connection() as db:
                db.execute("SELECT set_config('hnsw.ef_search', %s, true)",
                           (str(self.ef_search),))
                db.execute("SELECT set_config('hnsw.iterative_scan', 'strict_order', true)")
                rows = db.execute(statement, parameters).fetchall()
        except Exception as error:
            raise CandidateRetrievalError('PostgreSQL HNSW candidate query failed') from error

        per_group = {group: 0 for group in query_groups}
        positions: set[int] = set()
        for video_id, group in rows:
            position = self.index.get(canonical_id(video_id))
            if position is None:
                continue
            positions.add(position)
            per_group[group] += 1
        elapsed_ms = (perf_counter() - started) * 1000
        return CandidateSelection(
            np.asarray(sorted(positions), dtype=np.int64),
            per_group,
            elapsed_ms,
            self.candidate_limit,
        )
