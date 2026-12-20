"""Search the catalog with HNSW candidates and A--F reranking."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter

from cbvr.database.hybrid_search import PostgresHnswCandidateProvider
from cbvr.database.postgres_repository import load_database
from cbvr.features.combined import extract_query_from_path
from cbvr.retrieval.catalog import canonical_id
from cbvr.retrieval.engine import HybridSearchEngine, query_from_combined


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="Catalog video ID or path to a new MP4")
    parser.add_argument("--top-k", type=int, default=5, choices=range(1, 6))
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()

    catalog, profile, settings = load_database(include_settings=True)
    provider = PostgresHnswCandidateProvider(
        catalog_id=str(settings['catalog_id']), catalog=catalog,
        profile=profile, candidate_limit=int(settings['candidate_limit']),
        ef_search=int(settings['ef_search']),
    )
    engine = HybridSearchEngine(catalog, profile, provider)
    started = perf_counter()
    preprocessing = {}
    decode_seconds = 0.0
    try:
        if canonical_id(arguments.query) in engine.index:
            query = engine.catalog_query(arguments.query)
            query_id = catalog.video_ids[engine.index[canonical_id(arguments.query)]]
            extraction_seconds = 0.0
        else:
            query_path = Path(arguments.query)
            if not query_path.is_file():
                parser.error("Query is neither a catalog ID nor an existing video file")
            extracted = extract_query_from_path(query_path)
            query = query_from_combined(extracted)
            query_id = query_path.as_posix()
            extraction_seconds = extracted.elapsed_seconds
            preprocessing = extracted.preprocessing
            decode_seconds = extracted.decode_seconds
        result = engine.search(query, k=arguments.top_k, exclude_id=query_id)
    finally:
        provider.close()
    result.update(
        {
            "query": query_id,
            "extraction_seconds": extraction_seconds,
            "decode_normalize_seconds": decode_seconds,
            "preprocessing": preprocessing,
            "total_seconds": perf_counter() - started,
            "profile": "semantic-exact-v1",
        }
    )
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if arguments.output is None:
        print(payload, end="")
    else:
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        arguments.output.write_text(payload, encoding="utf-8")
        print(arguments.output.resolve())


if __name__ == "__main__":
    main()
