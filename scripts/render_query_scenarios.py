"""Render actual query diagnostics and publish compact, attributed measurements."""
import base64
from io import BytesIO
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image


SOURCE = Path('outputs/evaluation/query-scenarios')
DEST = Path('docs/00-source-documents/report-assets/section-3-4')


def main():
    summary = json.loads((SOURCE / 'summary.json').read_text(encoding='utf-8'))
    if len(summary['cases']) != 9:
        raise ValueError('Run all nine scenarios before rendering')
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / 'query-scenarios-results.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    cases = [('kth-10-frames', 'KTH 0,4 s: thiếu quan sát'),
             ('walking-new-2s', 'Đi bộ độc lập: 2 s'),
             ('walking-new-20s', 'Đi bộ độc lập: 20 s'),
             ('outside-animation', 'Ngoài KTH: hoạt hình 11,26 s')]
    columns = [('gray', 'Ảnh xám'), ('mask', 'Mặt nạ'), ('region', 'Vùng được đo'), ('motion', 'Luồng quang học')]
    plt.rcParams.update({'font.family': 'Arial', 'font.size': 11})
    fig, axes = plt.subplots(4, 4, figsize=(12, 10))
    for row, (key, label) in enumerate(cases):
        result = json.loads((SOURCE / f'{key}.json').read_text(encoding='utf-8'))
        # Fixed fourth time sample in every case; do not select for good masks.
        sample = result['visuals']['samples'][3]
        for col, (stage, title) in enumerate(columns):
            axis = axes[row, col]
            axis.imshow(Image.open(BytesIO(base64.b64decode(sample[stage].split(',', 1)[1]))).convert('RGB'))
            axis.set_xticks([])
            axis.set_yticks([])
            if row == 0:
                axis.set_title(title, fontweight='bold')
            if col == 0:
                axis.set_ylabel(label + f"\nt={sample['seconds']:.2f} s", fontsize=10)
    fig.suptitle('Bằng chứng từ chính lần trích truy vấn HTTP', fontsize=15, fontweight='bold')
    fig.text(.5, .014, 'Nguồn: KTH; OpenCV samples/data/vtest.avi và Megamind.avi. Mẫu thời gian thứ 4/6 của mỗi truy vấn.',
             ha='center', fontsize=9)
    fig.tight_layout(rect=(.03, .035, 1, .96))
    fig.savefig(DEST / 'query-scenarios.png', dpi=170)
    plt.close(fig)


if __name__ == '__main__':
    main()
