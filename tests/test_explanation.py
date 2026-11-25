"""Verify visual evidence and public API handling on actual decoded pixels."""
import json
from pathlib import Path
import unittest
import asyncio
import os
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np

from fastapi import HTTPException, Request

from cbvr.api.main import search_upload, search_catalog, explain_catalog, health, video
from cbvr.database.postgres_repository import DatabaseUnavailable
from cbvr.api.explanation import compare_features


class ExplanationTests(unittest.TestCase):
    def test_numeric_closeness_never_hides_mask_or_large_vector_changes(self):
        stored = {'a': SimpleNamespace(vector=np.array([1., 0.]), valid=np.array([True, False]))}
        new = {'a': SimpleNamespace(vector=np.array([1. + 1e-7, 0.]), valid=np.array([True, False]))}
        report = compare_features(new, stored)
        self.assertFalse(report['matches_stored_features'])
        self.assertTrue(report['numerically_equivalent'])
        new['a'].valid[1] = True
        self.assertFalse(compare_features(new, stored)['numerically_equivalent'])
        new['a'].valid[1] = False
        new['a'].vector[0] += .01
        self.assertFalse(compare_features(new, stored)['numerically_equivalent'])

    def test_upload_validation_and_unknown_catalog(self):
        async def receive():
            return {'type': 'http.request', 'body': b'', 'more_body': False}
        for filename, expected in [('x.txt', 415), ('x.mp4', 400)]:
            request = Request({'type': 'http', 'headers': []}, receive=receive)
            with self.assertRaises(HTTPException) as error:
                asyncio.run(search_upload(request, filename=filename, k=5))
            self.assertEqual(error.exception.status_code, expected)
        with patch('cbvr.api.main.search_engine') as engine, self.assertRaises(HTTPException) as error:
            engine.return_value.catalog_query.side_effect = KeyError('not-present')
            search_catalog('not-present', k=5)
        self.assertEqual(error.exception.status_code, 404)

    @unittest.skipUnless(Path('data/raw/boxing/person01_boxing_d1.mp4').is_file()
                         and os.getenv('CBVR_INTEGRATION_TESTS') == '1', 'requires dataset and opt-in PostgreSQL index')
    def test_visual_trace_reproduces_stored_features_and_serializes_without_nan(self):
        trace = explain_catalog('data/raw/boxing/person01_boxing_d1.mp4')
        self.assertTrue(trace['matches_stored_features'])
        self.assertEqual(len(trace['samples']), 6)
        for sample in trace['samples']:
            for key in ('gray', 'mask', 'region', 'motion', 'person32', 'difference'):
                self.assertTrue(sample[key].startswith('data:image/png;base64,'))
        json.dumps(trace, allow_nan=False)

    @unittest.skipUnless(os.getenv('CBVR_INTEGRATION_TESTS') == '1', 'requires opt-in PostgreSQL index')
    def test_low_coverage_explanation_does_not_claim_groups_are_used(self):
        result = search_catalog('data/raw/boxing/person16_boxing_d2.mp4', k=5)
        self.assertEqual(result['reason'], 'insufficient_features')
        self.assertEqual(result['query_groups'], [])
        self.assertTrue(all(not group['usable'] for group in result['explanation']['groups']))

    def test_database_outage_is_reported_as_service_unavailable(self):
        with patch('cbvr.api.main.database_summary', side_effect=DatabaseUnavailable('Database unavailable')):
            self.assertEqual(health().status_code, 503)
        with patch('cbvr.api.main.search_engine', side_effect=DatabaseUnavailable('Database unavailable')):
            for endpoint in (search_catalog, video, explain_catalog):
                with self.assertRaises(HTTPException) as error:
                    endpoint(video_id='x')
                self.assertEqual(error.exception.status_code, 503)


if __name__ == '__main__':
    unittest.main()
