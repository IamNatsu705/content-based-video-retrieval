"""Ranking and HNSW candidate boundary tests."""

import unittest
from contextlib import contextmanager

import numpy as np

from cbvr.features.combined import GROUPS, GROUP_SIZES
from cbvr.database.hybrid_search import PostgresHnswCandidateProvider
from cbvr.retrieval.catalog import Catalog, GroupMatrix
from cbvr.retrieval.engine import (
    CandidateSelection,
    CandidateRetrievalError,
    HybridSearchEngine,
    QueryGroup,
    SearchEngine,
    derived_group_vector,
    fit_search_profile,
)


def synthetic_catalog(size: int = 12) -> Catalog:
    video_ids = tuple(f"data/raw/synthetic/video-{index:02d}.mp4" for index in range(size))
    inputs = tuple(
        {"frame_count": 100, "pair_count": 99, "fps": 25.0, "height": 120, "width": 160}
        for _ in range(size)
    )
    groups = {}
    positions = np.arange(size, dtype=np.float64)
    for offset, group in enumerate(GROUPS, start=1):
        dimensions = GROUP_SIZES[group]
        columns = np.arange(1, dimensions + 1, dtype=np.float64)
        vectors = positions[:, None] * columns[None, :] / (dimensions + offset)
        vectors += np.sin((positions[:, None] + 1) * columns[None, :] * 0.01 * offset)
        groups[group] = GroupMatrix(
            vectors=vectors,
            valid=np.ones_like(vectors, dtype=bool),
            counts=np.full(size, 99, dtype=np.int32),
            ratios=np.ones(size, dtype=np.float64),
            quality=tuple({"synthetic": True} for _ in range(size)),
        )
    return Catalog(video_ids=video_ids, inputs=inputs, groups=groups)


class RetrievalRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = synthetic_catalog()
        cls.profile = fit_search_profile(cls.catalog, seed=7)

    def test_exact_search_excludes_query_and_returns_top_five(self):
        engine = SearchEngine(self.catalog, self.profile)
        query_id = self.catalog.video_ids[4]
        result = engine.search(engine.catalog_query(query_id), exclude_id=query_id)
        self.assertEqual(result["reason"], "ok")
        self.assertEqual(len(result["results"]), 5)
        self.assertNotIn(query_id, [row["video_id"] for row in result["results"]])
        self.assertEqual(result["results"][0]["video_id"], self.catalog.video_ids[3])
        self.assertEqual(result["results"][0]["groups"], list(GROUPS))

    def test_every_hit_passes_support_and_topk_is_prefix_consistent(self):
        catalog = synthetic_catalog(20)
        # Enough observed coordinates for each group but only ~55% support.
        for matrix in catalog.groups.values():
            matrix.valid[0, int(matrix.valid.shape[1] * .55):] = False
        engine = SearchEngine(catalog, self.profile)
        key = catalog.video_ids[4]
        query = engine.catalog_query(key)
        small = engine.search(query, k=3, exclude_id=key)['results']
        large = engine.search(query, k=19, exclude_id=key)['results']
        self.assertEqual([r['video_id'] for r in small], [r['video_id'] for r in large[:3]])
        self.assertNotIn(catalog.video_ids[0], [r['video_id'] for r in large])
        self.assertTrue(all(r['support'] >= .7 for r in large))
        for hit in large:
            self.assertAlmostEqual(sum(hit['weighted_contributions'].values()), hit['similarity'])

    def test_metadata_rename_preserves_scores_and_positions(self):
        renamed = Catalog(tuple(f'unrelated-{i}' for i in range(len(self.catalog.video_ids))),
                          self.catalog.inputs, self.catalog.groups)
        original = SearchEngine(self.catalog, self.profile)
        other = SearchEngine(renamed, fit_search_profile(renamed, seed=7))
        a = original.search(original.catalog_query(self.catalog.video_ids[4]))['results']
        b = other.search(other.catalog_query(renamed.video_ids[4]))['results']
        self.assertEqual([self.catalog.video_ids.index(r['video_id']) for r in a],
                         [renamed.video_ids.index(r['video_id']) for r in b])
        np.testing.assert_array_equal([r['similarity'] for r in a], [r['similarity'] for r in b])

    def test_candidate_rerank_uses_only_union_but_keeps_exact_scores(self):
        engine = SearchEngine(self.catalog, self.profile)
        key = self.catalog.video_ids[4]
        query = engine.catalog_query(key)
        exact = engine.search(query, exclude_id=key)
        positions = np.array([engine.index[r['video_id']] for r in exact['results']] + [0, 11])
        reranked = engine.search(query, exclude_id=key, candidate_positions=positions)
        self.assertEqual(exact['results'], reranked['results'])
        self.assertEqual(reranked['reranked_candidates'], 7)

    def test_hybrid_returns_only_eligible_ann_candidates_when_fewer_than_five(self):
        class TooSmallProvider:
            def select(self, query, query_groups, *, exclude_id):
                return CandidateSelection(np.array([0, 1]), {'a': 2}, .1, 2)

        engine = HybridSearchEngine(self.catalog, self.profile, TooSmallProvider())
        key = self.catalog.video_ids[4]
        result = engine.search(engine.catalog_query(key), exclude_id=key)
        self.assertEqual(result['mode'], 'hnsw_rerank')
        self.assertEqual(len(result['results']), 2)
        self.assertEqual(result['retrieval_trace']['strategy'], 'hnsw_rerank')
        self.assertIsNotNone(result['shortfall_reason'])

    def test_insufficient_query_does_not_call_ann_or_exact_scan(self):
        class NoCallProvider:
            def select(self, *args, **kwargs):
                raise AssertionError('ANN must not run for an unusable query')

        engine = HybridSearchEngine(self.catalog, self.profile, NoCallProvider())
        query = engine.catalog_query(self.catalog.video_ids[0])
        for group in GROUPS:
            query[group] = QueryGroup(query[group].vector, query[group].valid, 0, 0.0)
        result = engine.search(query)
        self.assertEqual(result['reason'], 'insufficient_features')
        self.assertEqual(result['reranked_candidates'], 0)
        self.assertEqual(result['retrieval_trace']['strategy'], 'hnsw_rerank')

    def test_provider_rejects_group_underfill_after_catalog_filtering(self):
        class FakeConnection:
            def execute(self, statement, parameters=None):
                self.rows = [(self_id, 'a')] if not isinstance(statement, str) else []
                return self

            def fetchall(self):
                return self.rows

        class FakePool:
            @contextmanager
            def connection(self):
                yield FakeConnection()

        self_id = self.catalog.video_ids[1]
        provider = PostgresHnswCandidateProvider(
            catalog_id='catalog', catalog=self.catalog,
            profile=self.profile, candidate_limit=5, ef_search=40, pool=FakePool(),
        )
        engine = HybridSearchEngine(self.catalog, self.profile, provider)
        query = engine.catalog_query(self.catalog.video_ids[4])
        with self.assertRaisesRegex(CandidateRetrievalError, 'group A: 1 of 5'):
            engine.search(query, exclude_id=self.catalog.video_ids[4])

    def test_derived_ann_vector_zero_fills_only_missing_or_inactive_dimensions(self):
        engine = SearchEngine(self.catalog, self.profile)
        query = engine.catalog_query(self.catalog.video_ids[3])['a']
        valid = query.valid.copy()
        valid[0] = False
        changed = QueryGroup(query.vector, valid, query.count, query.ratio)
        vector = derived_group_vector(changed, self.profile.groups['a'])
        self.assertEqual(vector.dtype, np.float32)
        self.assertEqual(vector[0], 0)
        selected = self.profile.groups['a'].active & valid
        self.assertTrue(np.all(np.isfinite(vector[selected])))


if __name__ == "__main__":
    unittest.main()
