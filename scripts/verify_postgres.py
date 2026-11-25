"""Read-only verification of PostgreSQL against the original A-F exports."""
import json
from pathlib import Path

import numpy as np

from cbvr.database.postgres_repository import load_database, database_summary
from cbvr.retrieval.catalog import load_catalog
from cbvr.retrieval.engine import SearchEngine, fit_search_profile


def main():
    source = load_catalog(Path('outputs/extracted-features'))
    restored, profile = load_database()
    expected_profile = fit_search_profile(source)
    assert restored.video_ids == source.video_ids
    assert restored.inputs == source.inputs
    assert profile.to_dict() == expected_profile.to_dict()
    for group in source.groups:
        left, right = source.groups[group], restored.groups[group]
        for field in ('vectors', 'valid', 'counts', 'ratios'):
            np.testing.assert_array_equal(getattr(left, field), getattr(right, field))
        assert left.quality == right.quality
    baseline, actual = SearchEngine(source, expected_profile), SearchEngine(restored, profile)
    for key in source.video_ids:
        assert baseline.search(baseline.catalog_query(key), exclude_id=key)['results'] == \
               actual.search(actual.catalog_query(key), exclude_id=key)['results']
    report = {'database': database_summary(), 'vectors_masks_quality_profile_exact': True,
              'queries_with_identical_results': len(source.video_ids),
              'reference': 'original six JSONL exports, not an embedded database'}
    path = Path('outputs/evaluation/postgres-migration.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
