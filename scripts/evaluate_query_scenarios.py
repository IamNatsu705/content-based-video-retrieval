"""Build attributed query fixtures and measure the real HTTP upload pipeline.

Source AVI files must exist under data/queries/assignment/sources. See
docs/06-evaluation/query-scenarios.md for download URLs and interpretation.
The script never inserts queries into the catalog or supplies labels to search.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from time import perf_counter
from urllib.request import Request, urlopen

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
QUERIES = ROOT / 'data/queries/assignment'
SOURCES = {
    'vtest': ('vtest.avi', '45cddc9490be69345cbdab64ca583be65987e864ca408038e648db99e10516cf'),
    'megamind': ('Megamind.avi', '0057387cb7e75c8fd1663b62cfdc51fa53f527795d0fe3c1fea2fd159d3130b5'),
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decode(path):
    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS)
    frames = []
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            frames.append(frame)
    finally:
        capture.release()
    if not frames or fps <= 0:
        raise ValueError(f'Cannot decode {path}')
    return frames, fps


def encode(path, frames, fps):
    height, width = frames[0].shape[:2]
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*'mp4v'), fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError('MP4 encoder is unavailable')
    try:
        for frame in frames:
            writer.write(frame)
    finally:
        writer.release()


def build_fixtures():
    QUERIES.mkdir(parents=True, exist_ok=True)
    source = ROOT / 'data/raw/boxing/person01_boxing_d1.mp4'
    frames, fps = decode(source)
    cases = []

    def add(name, selected, rate, origin, description):
        target = QUERIES / f'{name}.mp4'
        encode(target, selected, rate)
        cases.append({'case': name, 'path': target.relative_to(ROOT).as_posix(),
                      'source': origin, 'construction': description, 'sha256': sha256(target)})

    target = QUERIES / 'kth-renamed.mp4'
    shutil.copyfile(source, target)
    cases.append({'case': 'kth-renamed', 'path': target.relative_to(ROOT).as_posix(),
                  'source': source.relative_to(ROOT).as_posix(),
                  'construction': 'Byte-identical rename control; source remains in catalog',
                  'sha256': sha256(target)})
    for count in (2, 10, 30, 50):
        add(f'kth-{count}-frames', frames[:count], fps, str(cases[0]['source']),
            f'First {count} frames re-encoded; derived from catalog, not independent footage')
    add('kth-loop-5', frames * 5, fps, str(cases[0]['source']),
        'Five repetitions in fixture only; query pipeline does not loop; not independent footage')
    add('static-black', [np.zeros_like(frames[0])] * 50, 25, 'synthetic control',
        'Two seconds of black frames; no human or action, measured zero motion')
    indices = np.floor(np.arange(int(np.ceil(len(frames) * 30 / fps))) * fps / 30).astype(int)
    add('kth-30fps', [frames[min(i, len(frames)-1)] for i in indices], 30,
        str(cases[0]['source']), 'Same duration at 30 FPS using previous-frame sampling; re-encoded')
    for key, (filename, expected_hash) in SOURCES.items():
        path = QUERIES / 'sources' / filename
        if sha256(path) != expected_hash:
            raise ValueError(f'Source checksum mismatch: {filename}')
        source_frames, source_fps = decode(path)
        url = 'https://raw.githubusercontent.com/opencv/opencv/4.x/samples/data/' + filename
        if key == 'vtest':
            for seconds in (2, 20):
                start = int(10 * source_fps)
                add(f'walking-new-{seconds}s', source_frames[start:start + int(seconds * source_fps)],
                    source_fps, url, f'Independent surveillance pedestrians, interval [10,{10+seconds}) s; full frame')
        else:
            add('outside-animation', source_frames, source_fps, url,
                'Full independent animation clip, dialogue at dinner; outside six KTH actions')
    (QUERIES / 'manifest.json').write_text(json.dumps(cases, indent=2), encoding='utf-8')
    return cases


def run(base_url, output, repeats):
    cases = build_fixtures()
    output.mkdir(parents=True, exist_ok=True)
    # Warm catalog/profile and PostgreSQL pool; extraction is still fresh per request.
    with urlopen(base_url + '/api/videos', timeout=120) as response:
        catalog = json.load(response)
    summaries = []
    for case in cases:
        body = (ROOT / case['path']).read_bytes()
        runs = []
        first = None
        for repeat in range(repeats):
            started = perf_counter()
            request = Request(base_url + '/api/search/upload?filename=query.mp4', data=body,
                              headers={'Content-Type': 'video/mp4'}, method='POST')
            with urlopen(request, timeout=600) as response:
                result = json.load(response)
            elapsed = perf_counter() - started
            assert result['source'] == 'uploaded_video'
            scores = [row['similarity'] for row in result['results']]
            assert scores == sorted(scores, reverse=True)
            assert all(row['support'] >= .7 for row in result['results'])
            if first is None:
                first = result
                (output / f"{case['case']}.json").write_text(
                    json.dumps(result, ensure_ascii=False, allow_nan=False), encoding='utf-8')
            else:
                assert [(r['video_id'], r['similarity']) for r in first['results']] == [
                    (r['video_id'], r['similarity']) for r in result['results']], 'Unstable ranking'
            runs.append({'http_seconds': elapsed, **result['timings']})
        summary = {**case, 'preprocessing': first['preprocessing'], 'reason': first['reason'],
                   'mode': first['mode'],
                   'results': first['results'], 'retrieval_trace': first['retrieval_trace'],
                   'groups': [{k: g[k] for k in ('group', 'observations', 'observation_ratio',
                                                'valid_dimensions', 'usable')}
                              for g in first['explanation']['groups']],
                   'runs': runs, 'median_http_seconds': float(np.median([r['http_seconds'] for r in runs]))}
        summaries.append(summary)
        print(json.dumps({'case': case['case'], 'reason': first['reason'],
                          'top5': [(Path(r['video_id']).name, round(r['similarity'], 6)) for r in first['results']],
                          'usable': [g['group'] for g in summary['groups'] if g['usable']],
                          'seconds': summary['median_http_seconds']}), flush=True)
        (output / 'summary.json').write_text(json.dumps({'catalog_size': catalog['count'],
            'repeats': repeats, 'protocol': 'Sequential HTTP; catalog warmed; no self exclusion on uploads',
            'cases': summaries}, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:8092')
    parser.add_argument('--output', type=Path, default=ROOT / 'outputs/evaluation/query-scenarios')
    parser.add_argument('--repeats', type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('--repeats must be positive')
    run(args.base_url.rstrip('/'), args.output, args.repeats)
