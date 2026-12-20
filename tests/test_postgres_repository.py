"""Opt-in integration tests against a dedicated PostgreSQL database ending _test."""
import os
import unittest

import numpy as np
import psycopg
from psycopg.conninfo import conninfo_to_dict

from cbvr.database.postgres_repository import (
    DatabaseUnavailable, database_summary, load_database, search_runtime_settings,
    write_database,
)
from cbvr.database.hybrid_search import PostgresHnswCandidateProvider
from cbvr.retrieval.catalog import Catalog
from cbvr.retrieval.engine import SearchEngine, fit_search_profile
from test_retrieval_runtime import synthetic_catalog


@unittest.skipUnless(os.getenv('CBVR_TEST_DATABASE_URL'), 'set a dedicated CBVR_TEST_DATABASE_URL')
class PostgresRepositoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = os.environ['CBVR_TEST_DATABASE_URL']
        if not conninfo_to_dict(cls.dsn).get('dbname', '').endswith('_test'):
            raise ValueError('Integration database name must end in _test; do not use the application database')
        cls.catalog = synthetic_catalog()
        cls.profile = fit_search_profile(cls.catalog, seed=7)

    def setUp(self):
        write_database(self.dsn, self.catalog, self.profile, overwrite=True)

    def test_round_trip_and_ranking_preserved(self):
        catalog, profile, settings = load_database(self.dsn, include_settings=True)
        self.assertEqual(settings['catalog_id'], database_summary(self.dsn)['catalog_id'])
        self.assertEqual(catalog.video_ids, self.catalog.video_ids)
        self.assertEqual(profile.to_dict(), self.profile.to_dict())
        for group in catalog.groups:
            np.testing.assert_array_equal(catalog.groups[group].vectors, self.catalog.groups[group].vectors)
            np.testing.assert_array_equal(catalog.groups[group].valid, self.catalog.groups[group].valid)
            self.assertEqual(catalog.groups[group].quality, self.catalog.groups[group].quality)
        original, restored = SearchEngine(self.catalog, self.profile), SearchEngine(catalog, profile)
        key = catalog.video_ids[4]
        self.assertEqual(original.search(original.catalog_query(key))['results'],
                         restored.search(restored.catalog_query(key))['results'])
        summary = database_summary(self.dsn)
        self.assertEqual(summary['videos'], 12)
        self.assertEqual(summary['feature_rows'], 72)

    def test_explicit_publication_retains_previous_snapshot(self):
        before = database_summary(self.dsn)
        with self.assertRaises(FileExistsError):
            write_database(self.dsn, self.catalog, self.profile)
        self.assertEqual(database_summary(self.dsn), before)
        new_id = write_database(self.dsn, self.catalog, self.profile, overwrite=True)
        after = database_summary(self.dsn)
        self.assertNotEqual(new_id, before['catalog_id'])
        self.assertEqual(after['catalog_id'], new_id)
        self.assertEqual(after['catalog_versions'], before['catalog_versions'] + 1)

    def test_failed_import_does_not_publish_or_leave_partial_snapshot(self):
        before = database_summary(self.dsn)
        inputs = list(self.catalog.inputs)
        inputs[0] = {**inputs[0], 'fps': -1}
        invalid = Catalog(self.catalog.video_ids, tuple(inputs), self.catalog.groups)
        with self.assertRaises(DatabaseUnavailable):
            write_database(self.dsn, invalid, self.profile, overwrite=True)
        self.assertEqual(database_summary(self.dsn), before)

    def test_sql_constraints_reject_bad_dimension_and_orphan(self):
        catalog_id = database_summary(self.dsn)['catalog_id']
        with self.assertRaises(psycopg.errors.CheckViolation):
            with psycopg.connect(self.dsn, connect_timeout=5) as db:
                db.execute('UPDATE cbvr.feature_groups SET vector=ARRAY[1.0]::float8[] WHERE catalog_id=%s',
                           (catalog_id,))
        with self.assertRaises(psycopg.errors.ForeignKeyViolation):
            with psycopg.connect(self.dsn, connect_timeout=5) as db:
                db.execute("UPDATE cbvr.feature_groups SET video_id='missing' "
                           "WHERE catalog_id=%s AND video_id=%s AND group_code='a'",
                           (catalog_id, self.catalog.video_ids[0]))

    def test_six_hnsw_candidate_spaces_feed_the_exact_reranker(self):
        catalog, profile = load_database(self.dsn)
        settings = search_runtime_settings(self.dsn)
        self.assertEqual(settings['strategy'], 'hnsw_rerank')
        self.assertEqual(settings['candidate_limit'], 50)
        self.assertEqual(settings['ef_search'], 200)
        provider = PostgresHnswCandidateProvider(
            catalog_id=settings['catalog_id'], catalog=catalog,
            profile=profile, candidate_limit=12, ef_search=40, dsn=self.dsn,
        )
        try:
            engine = SearchEngine(catalog, profile)
            key = catalog.video_ids[4]
            query = engine.catalog_query(key)
            groups = tuple(group for group in catalog.groups
                           if engine.query_group_usable(group, query[group]))
            selection = provider.select(query, groups, exclude_id=key)
            exact = engine.search(query, exclude_id=key)
            reranked = engine.search(query, exclude_id=key,
                                     candidate_positions=selection.positions)
            self.assertEqual(exact['results'], reranked['results'])
            self.assertEqual(set(selection.per_group_counts), set(catalog.groups))
        finally:
            provider.close()

    def test_catalog_without_ann_configuration_is_not_served(self):
        catalog_id = database_summary(self.dsn)['catalog_id']
        with psycopg.connect(self.dsn, connect_timeout=5) as db:
            db.execute('DELETE FROM cbvr.search_runtime_config WHERE catalog_id=%s',
                       (catalog_id,))
        with self.assertRaisesRegex(ValueError, 'no HNSW runtime configuration'):
            search_runtime_settings(self.dsn)
        with self.assertRaisesRegex(ValueError, 'no HNSW runtime configuration'):
            database_summary(self.dsn)
