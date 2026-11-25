"""Publish a versioned PostgreSQL catalog from A--F JSONL exports."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cbvr.database.postgres_repository import database_summary, write_database
from cbvr.retrieval.catalog import load_catalog
from cbvr.retrieval.engine import fit_search_profile


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-root",
        type=Path,
        default=Path("outputs/extracted-features"),
        help="Root containing feature-a through feature-f exports",
    )
    parser.add_argument("--force", action="store_true", help="Publish a new version; retain the old catalog")
    parser.add_argument("--seed", type=int, default=20261125)
    arguments = parser.parse_args()

    catalog = load_catalog(arguments.input_root)
    profile = fit_search_profile(catalog, arguments.seed)
    write_database(None, catalog, profile, overwrite=arguments.force)
    print(json.dumps(database_summary(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
