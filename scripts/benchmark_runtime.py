"""Compare exact-search implementations and evaluate production ranking by person folds."""
import argparse
import json
from pathlib import Path
import re
from statistics import median
from time import perf_counter

import numpy as np

from cbvr.database.postgres_repository import load_database, database_summary
from cbvr.features.combined import GROUPS
from cbvr.retrieval.catalog import Catalog, GroupMatrix
from cbvr.retrieval.engine import SearchEngine, fit_search_profile


def subset(catalog, indices):
    return Catalog(tuple(catalog.video_ids[i] for i in indices),
                   tuple(catalog.inputs[i] for i in indices),
                   {g: GroupMatrix(m.vectors[indices], m.valid[indices], m.counts[indices],
                                   m.ratios[indices], tuple(m.quality[i] for i in indices))
                    for g, m in catalog.groups.items()})


def timing(samples):
    return {"median_ms": median(samples), "p95_ms": float(np.quantile(samples, .95)),
            "samples": len(samples)}


def benchmark(catalog, profile):
    # This reference keeps identical ranking and deliberately rebuilds column
    # views each query, reproducing the original allocation strategy.
    class RebuildColumns(SearchEngine):
        def search(self, *args, **kwargs):
            for g in GROUPS:
                active = self.profile.groups[g].active
                self._active_z[g] = self._z[g][:, active]
                self._active_masks[g] = self.catalog.groups[g].valid[:, active]
            return super().search(*args, **kwargs)

    reference, optimized = RebuildColumns(catalog, profile), SearchEngine(catalog, profile)
    old_times, new_times = [], []
    max_delta = 0.
    for repeat in range(3):
        for key in catalog.video_ids:
            q = optimized.catalog_query(key)
            outputs = {}
            # Alternate order to reduce systematic warm-cache/order bias.
            modes = [(reference, old_times), (optimized, new_times)]
            if repeat % 2:
                modes.reverse()
            for engine, times in modes:
                start = perf_counter()
                result = engine.search(q, exclude_id=key)
                times.append((perf_counter() - start) * 1000)
                outputs[id(engine)] = result
            old, new = outputs[id(reference)]["results"], outputs[id(optimized)]["results"]
            assert [x["video_id"] for x in old] == [x["video_id"] for x in new]
            for a, b in zip(old, new):
                max_delta = max(max_delta, abs(a["similarity"] - b["similarity"]))
    return {"before_rebuild_columns": timing(old_times), "after_cached_columns": timing(new_times),
            "speedup": median(old_times) / median(new_times), "top5_identical_queries": len(new_times),
            "max_score_delta": max_delta, "scope": "RAM ranking only; excludes decode, extraction, HTTP and visual rendering"}


def evaluate(catalog):
    # Labels/person IDs enter only here, after descriptors have been loaded.
    people = np.array([int(re.search(r"person(\d+)_", Path(k).name)[1]) for k in catalog.video_ids])
    rows = []
    for fold in range(5):
        train = np.flatnonzero((people - 1) % 5 != fold)
        test = np.flatnonzero((people - 1) % 5 == fold)
        gallery = subset(catalog, train)
        engine = SearchEngine(gallery, fit_search_profile(gallery, seed=20261125 + fold))
        test_catalog = subset(catalog, test)
        # Only catalog_query is used on this engine, no fitting on test data.
        query_reader = SearchEngine(test_catalog, engine.profile)
        labels = [Path(key).parent.name for key in gallery.video_ids]
        for key in test_catalog.video_ids:
            result = engine.search(query_reader.catalog_query(key))
            relevant = np.array([Path(hit["video_id"]).parent.name == Path(key).parent.name
                                 for hit in result["results"]], dtype=bool)
            ranks = np.arange(1, len(relevant) + 1)
            rows.append({"video_id": key, "fold": fold, "label": Path(key).parent.name,
                         "served": bool(len(relevant)), "full_top5": len(relevant) == 5,
                         "p5": float(relevant.sum() / 5),
                         "ap5": float(np.sum(np.cumsum(relevant) / ranks * relevant) / 5),
                         "random_p5": labels.count(Path(key).parent.name) / len(labels),
                         "reason": result["reason"]})
        print(f"fold {fold}: {len(test)} queries", flush=True)
    def summary(items):
        return {"queries": len(items), "served": sum(r['served'] for r in items),
                "full_top5": sum(r['full_top5'] for r in items),
                "precision_at_5": float(np.mean([r['p5'] for r in items])),
                "map_at_5": float(np.mean([r['ap5'] for r in items])),
                "random_expected_precision_at_5": float(np.mean([r['random_p5'] for r in items]))}
    return {"protocol": "5 person-disjoint folds; profile fitted only on gallery; exploratory comparison, not a new untouched test set",
            "overall": summary(rows),
            "by_action": {label: summary([r for r in rows if r['label'] == label]) for label in sorted(set(r['label'] for r in rows))},
            "rows": rows}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('outputs/evaluation/postgres-runtime-review.json'))
    args = parser.parse_args()
    cold = []
    for _ in range(5):
        start = perf_counter()
        catalog, profile = load_database()
        SearchEngine(catalog, profile)
        cold.append((perf_counter() - start) * 1000)
    report = {"database": database_summary(), "database_load_and_prepare": timing(cold), "ranking": benchmark(catalog, profile),
              "evaluation": evaluate(catalog)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({"load": report['database_load_and_prepare'], "ranking": report['ranking'],
                      "evaluation": report['evaluation']['overall']}, indent=2))
