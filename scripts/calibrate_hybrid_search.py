"""Benchmark HNSW candidate limits against exact Top-5 and optionally activate one."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from cbvr.database.hybrid_search import PostgresHnswCandidateProvider
from cbvr.database.postgres_repository import connection, load_database, search_runtime_settings
from cbvr.features.combined import GROUPS
from cbvr.retrieval.engine import SearchEngine


def timing(values: list[float]) -> dict[str, float]:
    return {
        'median_ms': float(np.median(values)),
        'p95_ms': float(np.quantile(values, .95)),
    }


def measure(engine, provider, keys: list[str]) -> dict[str, object]:
    exact_times: list[float] = []
    hybrid_times: list[float] = []
    agreements: list[bool] = []
    recalls: list[float] = []
    unions: list[int] = []
    failures: list[str] = []
    for key in keys:
        query = engine.catalog_query(key)
        started = perf_counter()
        exact = engine.search(query, exclude_id=key)
        exact_times.append((perf_counter() - started) * 1000)
        expected = [row['video_id'] for row in exact['results']]
        query_groups = tuple(g for g in GROUPS if engine.query_group_usable(g, query[g]))
        try:
            started = perf_counter()
            selection = provider.select(query, query_groups, exclude_id=key)
            candidate = engine.search(
                query, exclude_id=key, candidate_positions=selection.positions
            )
            hybrid_times.append((perf_counter() - started) * 1000)
            unions.append(int(selection.positions.size))
            actual = [row['video_id'] for row in candidate['results']]
            agreements.append(actual == expected)
            if expected:
                recalls.append(len(set(actual) & set(expected)) / len(expected))
        except Exception as error:
            failures.append(f'{key}: {error}')
            hybrid_times.append(float('inf'))
            agreements.append(False)
            if expected:
                recalls.append(0.0)
            unions.append(0)
    return {
        'queries': len(keys),
        'top5_agreement': float(np.mean(agreements)),
        'served_queries': len(recalls),
        'recall_at_5': float(np.mean(recalls)) if recalls else 1.0,
        'exact': timing(exact_times),
        'hybrid': timing(hybrid_times),
        'candidate_union': timing([float(value) for value in unions]),
        'failures': failures[:20],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-limits', default='20,50,100,200')
    parser.add_argument('--ef-search', type=int, default=200)
    parser.add_argument('--max-queries', type=int, default=0,
                        help='0 evaluates the complete catalog')
    parser.add_argument('--activate', action='store_true',
                        help='Persist HNSW only if agreement is complete and p95 improves by at least 10 percent')
    parser.add_argument('--output', type=Path,
                        default=Path('outputs/evaluation/hybrid-search-calibration.json'))
    arguments = parser.parse_args()

    catalog, profile = load_database()
    settings = search_runtime_settings()
    keys = list(catalog.video_ids)
    if arguments.max_queries and arguments.max_queries < len(keys):
        indices = np.linspace(0, len(keys) - 1, arguments.max_queries, dtype=int)
        keys = [keys[index] for index in indices]
    limits = sorted({int(value) for value in arguments.candidate_limits.split(',')})
    if any(value < 5 or value > 1000 for value in limits):
        raise ValueError('candidate limits must be between 5 and 1000')

    engine = SearchEngine(catalog, profile)
    trials = []
    for limit in limits:
        provider = PostgresHnswCandidateProvider(
            catalog_id=str(settings['catalog_id']),
            video_ids=catalog.video_ids,
            profile=profile,
            candidate_limit=limit,
            ef_search=max(arguments.ef_search, limit),
        )
        try:
            result = measure(engine, provider, keys)
        finally:
            provider.close()
        result['candidate_limit'] = limit
        result['ef_search'] = max(arguments.ef_search, limit)
        result['qualifies'] = bool(
            result['top5_agreement'] == 1.0
            and result['hybrid']['p95_ms'] <= result['exact']['p95_ms'] * .9
        )
        trials.append(result)
        print(json.dumps({key: result[key] for key in (
            'candidate_limit', 'top5_agreement', 'recall_at_5', 'exact', 'hybrid', 'qualifies'
        )}, ensure_ascii=False), flush=True)

    qualified = [trial for trial in trials if trial['qualifies']]
    chosen = min(qualified, key=lambda item: item['hybrid']['p95_ms']) if qualified else min(
        trials, key=lambda item: (-item['top5_agreement'], item['hybrid']['p95_ms'])
    )
    strategy = 'hnsw_rerank' if qualified else 'exact'
    report = {
        'catalog_id': settings['catalog_id'],
        'catalog_size': len(catalog.video_ids),
        'activation_rule': 'Top-5 agreement = 100% and hybrid p95 <= 90% of exact p95',
        'recommended_strategy': strategy,
        'chosen_candidate_limit': chosen['candidate_limit'],
        'trials': trials,
    }
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

    if arguments.activate:
        with connection() as db:
            db.execute(
                'UPDATE cbvr.search_runtime_config SET strategy=%s,candidate_limit=%s,'
                'ef_search=%s,evaluated_queries=%s,top5_agreement=%s,recall_at_5=%s,'
                'exact_p95_ms=%s,hybrid_p95_ms=%s,updated_at=now() WHERE catalog_id=%s',
                (strategy, chosen['candidate_limit'], chosen['ef_search'], chosen['queries'],
                 chosen['top5_agreement'], chosen['recall_at_5'], chosen['exact']['p95_ms'],
                 chosen['hybrid']['p95_ms'], settings['catalog_id'])
            )
        print(f'activated strategy={strategy} for catalog={settings["catalog_id"]}')


if __name__ == '__main__':
    main()
