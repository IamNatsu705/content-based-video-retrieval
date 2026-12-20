"""Audit quality rejection on the same five person-disjoint evaluation folds."""
from collections import Counter
import json
from pathlib import Path
import re

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from benchmark_runtime import subset
from cbvr.database.postgres_repository import load_database
from cbvr.preprocessing.person_region import estimate_person_regions
from cbvr.preprocessing.video_reader import load_gray_video
from cbvr.retrieval.engine import SearchEngine, fit_search_profile


DEST = Path('docs/00-source-documents/report-assets/section-3-4')


def main():
    catalog, _ = load_database()
    people = np.array([int(re.search(r'person(\d+)_', key)[1]) for key in catalog.video_ids])
    failures = []
    for fold in range(5):
        gallery = subset(catalog, np.flatnonzero((people - 1) % 5 != fold))
        engine = SearchEngine(gallery, fit_search_profile(gallery, seed=20261125 + fold))
        query_reader = SearchEngine(catalog, engine.profile)
        for i in np.flatnonzero((people - 1) % 5 == fold):
            key = catalog.video_ids[i]
            query = query_reader.catalog_query(key)
            result = engine.search(query)
            if result['reason'] != 'insufficient_features':
                continue
            failures.append({'video_id': key, 'fold': fold, 'input': catalog.inputs[i],
                             'groups': {g: {'observations': int(m.counts[i]),
                                             'observation_ratio': float(m.ratios[i]),
                                             'usable': engine.query_group_usable(g, query[g]),
                                             'quality': m.quality[i]}
                                        for g, m in catalog.groups.items()}})
    summary = {'protocol': 'Five person folds; gallery profile seed 20261125 + fold; unchanged raw vectors',
               'failed_count': len(failures),
               'by_action': dict(Counter(Path(x['video_id']).parent.name for x in failures)),
               'by_scene': dict(Counter(Path(x['video_id']).stem.split('_')[-1] for x in failures)),
               'threshold_violations': {g: {
                   'count_below_25': sum(x['groups'][g]['observations'] < 25 for x in failures),
                   'ratio_below_half': sum(x['groups'][g]['observation_ratio'] < .5 for x in failures)}
                   for g in catalog.groups}, 'failures': failures}
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / 'quality-failures.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'failures'}, indent=2))
    examples = ['boxing/person16_boxing_d2.mp4', 'running/person07_running_d1.mp4',
                'running/person04_running_d2.mp4']
    plt.rcParams.update({'font.family': 'Arial', 'font.size': 10})
    fig, axes = plt.subplots(3, 4, figsize=(12, 9))
    for row, name in enumerate(examples):
        video = load_gray_video(Path('data/raw') / name)
        regions = estimate_person_regions(video.frames)
        for col, index in enumerate(np.linspace(0, video.frame_count - 1, 4, dtype=int)):
            axis = axes[row, col]
            frame = np.repeat(video.frames[index, :, :, None], 3, axis=2).astype(float) / 255
            frame[regions.masks[index]] = .6 * frame[regions.masks[index]] + .4 * np.array([0, 1, 0])
            axis.imshow(frame)
            axis.set_title(f"Frame {index}: " + ('vùng hợp lệ' if regions.valid[index] else 'vùng không hợp lệ'))
            axis.set_xticks([])
            axis.set_yticks([])
            if col == 0:
                axis.set_ylabel(Path(name).stem.replace('person', 'p'), fontsize=9)
    fig.suptitle('Ba ca bị từ chối: bốn mốc thời gian cố định', fontsize=14, fontweight='bold')
    fig.text(.5, .015, 'Nguồn: KTH. Xanh là mặt nạ thuật toán; không phải phân đoạn chuẩn do con người gán.', ha='center', fontsize=9)
    fig.tight_layout(rect=(0, .04, 1, .96), h_pad=2.5)
    fig.savefig(DEST / 'quality-failures.png', dpi=170)
    plt.close(fig)


if __name__ == '__main__':
    main()
