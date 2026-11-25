"""Exercise the local HTTP demo and save reproducible intermediate evidence."""
import argparse
import base64
import json
from pathlib import Path
from time import perf_counter
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def run(base_url, output, allow_numeric_drift=False):
    output.mkdir(parents=True, exist_ok=True)
    checks = []

    def get(route, **params):
        url = base_url + route + ('?' + urlencode(params) if params else '')
        with urlopen(url, timeout=120) as response:
            return json.load(response)

    health = get('/health')
    assert health['status'] == 'ok', health
    assert health['backend'] == 'postgresql', health
    assert health['schema_version'] >= 2, health
    assert health['search']['strategy'] in ('exact', 'hnsw_rerank'), health
    assert get('/api/videos')['count'] == health['videos']
    for route, expected in [('/', 'Các bước trung gian'.encode('utf-8')),
                            ('/app.js', b'function renderVisuals'),
                            ('/style.css', b'@media')]:
        with urlopen(base_url + route, timeout=30) as response:
            assert expected in response.read(), route
    checks.append('health, catalog and three frontend assets served')
    success = 'data/raw/boxing/person01_boxing_d1.mp4'
    failure = 'data/raw/boxing/person16_boxing_d2.mp4'
    for name, key in [('success', success), ('low-coverage', failure)]:
        result = get('/api/search/catalog', video_id=key)
        assert result['retrieval_trace']['strategy'] in (
            'exact', 'hnsw_rerank', 'exact_fallback'
        )
        assert result['retrieval_trace']['reranked_candidates'] >= len(result['results'])
        if name == 'success':
            assert len(result['results']) == 5
            assert key not in [hit['video_id'] for hit in result['results']]
            assert all(hit['support'] >= .7 for hit in result['results'])
        else:
            assert result['reason'] == 'insufficient_features', result['reason']
            assert all(not group['usable'] for group in result['explanation']['groups'])
        assert sum(len(g['fields']) for g in result['explanation']['groups']) == 324
        trace = get('/api/explain/catalog', video_id=key)
        exact = trace['matches_stored_features']
        assert exact or (allow_numeric_drift and trace.get('numerically_equivalent')), key
        assert len(trace['samples']) == 6
        (output / f'{name}.json').write_text(
            json.dumps({'search': result, 'visuals': trace}, ensure_ascii=False,
                       allow_nan=False, indent=2), encoding='utf-8')
        for index, sample in enumerate(trace['samples']):
            for stage in ('gray', 'mask', 'region', 'motion', 'person32', 'difference'):
                (output / f'{name}-{index}-{stage}.png').write_bytes(
                    base64.b64decode(sample[stage].split(',', 1)[1]))
        checks.append(f'{name}: {result["reason"]}; 324 fields; six visual samples; '
                      f'vectors {"exactly match" if exact else "numerically close, NOT bit-exact to"} DB')
    started = perf_counter()
    request = Request(base_url + '/api/search/upload?filename=renamed-query.mp4',
                      data=Path(success).read_bytes(),
                      headers={'Content-Type': 'video/mp4'}, method='POST')
    with urlopen(request, timeout=120) as response:
        upload = json.load(response)
    assert upload['results'][0]['video_id'] == success
    score = upload['results'][0]['similarity']
    assert abs(score - 1) < (1e-6 if allow_numeric_drift else 1e-12)
    assert upload['visuals']['source'] == 'query_extraction'
    checks.append(f'upload renamed file: original rank 1, score {score:.12f}; HTTP {perf_counter() - started:.3f}s')
    with urlopen(base_url + '/api/video?' + urlencode({'video_id': success}), timeout=60) as response:
        assert response.headers.get_content_type() == 'video/webm'
        assert len(response.read()) > 0
    checks.append('catalog video WebM served')
    for route, status in [('/api/search/catalog?video_id=missing', 404),
                          ('/api/video?video_id=../../private.mp4', 404),
                          ('/api/search/catalog?video_id=x&k=0', 422)]:
        try:
            urlopen(base_url + route, timeout=30)
        except HTTPError as error:
            assert error.code == status, (route, error.code)
        else:
            raise AssertionError(f'Expected {status}: {route}')
    checks.append('unknown ID, path traversal and invalid k rejected')
    report = {'health': health, 'checks': checks, 'allow_numeric_drift': allow_numeric_drift,
              'browser_visual_qa': 'not performed; HTTP and artifact checks only'}
    (output / 'summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    parser.add_argument('--output', type=Path, default=Path('outputs/evaluation/postgres-runtime-smoke'))
    parser.add_argument('--allow-numeric-drift', action='store_true',
                        help='Report bounded cross-platform extraction drift separately from exact equality')
    args = parser.parse_args()
    run(args.base_url.rstrip('/'), args.output, args.allow_numeric_drift)
