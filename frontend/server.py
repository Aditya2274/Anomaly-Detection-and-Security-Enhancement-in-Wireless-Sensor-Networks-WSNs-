#!/usr/bin/env python3
"""TERF Security Operations Console server — serves the live WSN intrusion detection dashboard.

Static pages and the dataset need only the Python standard library. The sandbox's
/api/predict endpoint additionally needs numpy, pandas, scikit-learn and joblib
(the project .venv); without them the console falls back to its rule-based view.

Run: python3 frontend/server.py 8000   ->   open http://localhost:8000
     (use .venv/bin/python to enable real TERF inference)

Endpoints
  GET  /api/model-info  model status, features, and the fixed values used for
                        features the sandbox does not expose
  POST /api/predict     JSON {DATA_R, DATA_F, ADV_S, JOIN_S, SCH_S, SCH_R, Energy}
                        -> TERF class, class probabilities, trust scores
  GET  /api/predict-row?row=N  live TERF inference on dataset row N using all 19 of its
                        real features (feeds the console's Live Stream)
  GET  /api/benchmarks  model comparison + per-class metrics read from the pipeline/02
                        result files (no numbers are hard-coded in the page)
  GET  /api/predictions-meta  provenance of results/terf_predictions.csv and whether it
                        still matches the current model and dataset (SHA-256)
  GET  /terf_predictions.csv  TERF prediction for every dataset row (pipeline/08)
"""
import json, math, os, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, 'index.html')
DATA_CSV = os.path.abspath(os.path.join(HERE, '..', 'results', 'wsn_attack_simulation.csv'))
MODEL_PATH = os.path.abspath(os.path.join(HERE, '..', 'results', 'terf_model.joblib'))
PRED_CSV = os.path.abspath(os.path.join(HERE, '..', 'results', 'terf_predictions.csv'))
PRED_META = os.path.abspath(os.path.join(HERE, '..', 'results', 'terf_predictions_meta.json'))
RES_DIR = os.path.abspath(os.path.join(HERE, '..', 'results'))
BENCH_FILES = {
    'comparison': os.path.join(RES_DIR, 'cyberattack_model_comparison.csv'),
    'per_class': os.path.join(RES_DIR, 'cyberattack_per_class_metrics.csv'),
    'report': os.path.join(RES_DIR, 'cyberattack_report.txt'),
}
MAX_BODY = 4096

# Sandbox inputs: name -> (min, max). Everything else is held at a typical value.
SANDBOX_INPUTS = {
    'DATA_R': (0, 1000), 'DATA_F': (0, 1000),
    'ADV_S': (0, 500), 'JOIN_S': (0, 500), 'SCH_S': (0, 500), 'SCH_R': (0, 500),
    'Energy': (0.0, 2.0),
}
# Used only if the dataset CSV is missing: medians of Normal rows in
# results/wsn_attack_simulation.csv (seed 42).
FALLBACK_TYPICAL = {
    'Is_CH': 0.0, 'who_CH': 50.0, 'Dist_To_CH': 47.42, 'Rank': 3.0,
    'ADV_R': 16.0, 'JOIN_R': 6.0, 'DATA_S': 44.0,
}

MODEL = {'ok': False, 'error': 'not loaded'}


def load_model():
    """Load the TERF bundle saved by pipeline/02 and the typical values for hidden features."""
    try:
        import joblib
        import pandas as pd
        bundle = joblib.load(MODEL_PATH)
        # Single-row requests: a parallel thread pool per call only adds latency.
        # n_jobs does not change the forest's predictions.
        bundle['model'].n_jobs = 1
        typical, source = dict(FALLBACK_TYPICAL), 'built-in defaults'
        df = None
        if os.path.exists(DATA_CSV):
            df = pd.read_csv(DATA_CSV)
            med = df[df['Attack_Type'] == 'Normal'][list(FALLBACK_TYPICAL)].median()
            typical = {k: float(v) for k, v in med.items()}
            source = 'median of Normal rows in results/wsn_attack_simulation.csv'
        MODEL.update({
            'ok': True, 'error': None, 'pd': pd,
            'model': bundle['model'], 'scaler': bundle['scaler'],
            'features': list(bundle['features']), 'classes': list(bundle['classes']),
            'typical': typical, 'typical_source': source,
            # Full dataset + held-out rows, for /api/predict-row (None if the CSV is missing)
            'df': df,
            'test_rows': set(int(i) for i in bundle.get('test_index', [])),
        })
    except Exception as e:  # missing packages or model file: console uses its rule-based fallback
        MODEL.update({'ok': False, 'error': f'{type(e).__name__}: {e}'})


_HASH_CACHE = {}


def _sha256(path):
    """SHA-256 of a file, cached by (size, mtime) so repeated requests stay cheap."""
    import hashlib
    st = os.stat(path)
    key = (path, st.st_size, st.st_mtime_ns)
    if key not in _HASH_CACHE:
        h = hashlib.sha256()
        with open(path, 'rb') as f:
            for block in iter(lambda: f.read(1 << 20), b''):
                h.update(block)
        _HASH_CACHE[key] = h.hexdigest()
    return _HASH_CACHE[key]


def predictions_meta():
    """Describe results/terf_predictions.csv and check it was made from the current
    model and dataset. A stale file is reported, never silently served as current."""
    fix = 'Run: .venv/bin/python pipeline/08_predict_dataset.py'
    if not (os.path.exists(PRED_CSV) and os.path.exists(PRED_META)):
        return {'fresh': False, 'reason': 'results/terf_predictions.csv not found. ' + fix}
    try:
        with open(PRED_META) as f:
            meta = json.load(f)
    except ValueError as e:
        return {'fresh': False, 'reason': f'prediction metadata unreadable ({e}). ' + fix}
    problems = []
    if not os.path.exists(MODEL_PATH) or meta.get('model_sha256') != _sha256(MODEL_PATH):
        problems.append('the model file changed since the predictions were made')
    if not os.path.exists(DATA_CSV) or meta.get('dataset_sha256') != _sha256(DATA_CSV):
        problems.append('the dataset changed since the predictions were made')
    meta['fresh'] = not problems
    meta['reason'] = ('; '.join(problems) + '. ' + fix) if problems else None
    return meta


def benchmarks():
    """Read the pipeline/02 result files. Standard library only, so it works without the .venv."""
    import csv
    missing = [os.path.relpath(f, os.path.join(HERE, '..')) for f in BENCH_FILES.values() if not os.path.exists(f)]
    if missing:
        raise FileNotFoundError('missing ' + ', '.join(missing) + '. Run: .venv/bin/python pipeline/02_train_and_evaluate_terf.py')
    with open(BENCH_FILES['comparison'], newline='') as f:
        models = list(csv.DictReader(f))
    with open(BENCH_FILES['per_class'], newline='') as f:
        per_class = list(csv.DictReader(f))
    run_date, test_records = None, None
    with open(BENCH_FILES['report']) as f:
        for line in f:
            if 'Date:' in line:
                run_date = line.split('Date:', 1)[1].strip()
            if 'Total records:' in line and 'Test:' in line:
                test_records = int(line.split('Test:', 1)[1].split(')')[0].replace(',', '').strip())
    return {
        'source': {'comparison': 'results/cyberattack_model_comparison.csv',
                   'per_class': 'results/cyberattack_per_class_metrics.csv',
                   'report': 'results/cyberattack_report.txt',
                   'script': 'pipeline/02_train_and_evaluate_terf.py'},
        'run_date': run_date,
        'test_records': test_records,
        'models': models,
        'per_class': per_class,
    }


def build_features(inp):
    """Assemble the 19 TERF features exactly as pipeline/01 computes them."""
    x = dict(MODEL['typical'])
    x.update({k: inp[k] for k in SANDBOX_INPUTS})
    x['DATA_D'] = x['DATA_R'] - x['DATA_F']
    eps = 1e-4
    control = x['ADV_S'] + x['JOIN_S'] + x['SCH_S']
    total = x['DATA_S'] + x['DATA_R'] + control + eps
    x['Direct_Trust'] = min(1.0, max(0.0, x['DATA_F'] / (x['DATA_R'] + eps)))
    x['Energy_Trust'] = min(1.0, max(0.0, x['Energy'] / 2.0))
    x['Control_Trust'] = min(1.0, max(0.0, 1.0 - (control / total) * 1.6))
    x['Composite_Trust'] = 0.50 * x['Direct_Trust'] + 0.30 * x['Control_Trust'] + 0.20 * x['Energy_Trust']
    return x


def parse_input(body):
    try:
        data = json.loads(body)
    except ValueError:
        raise ValueError('body must be JSON')
    if not isinstance(data, dict):
        raise ValueError('body must be a JSON object')
    out = {}
    for name, (lo, hi) in SANDBOX_INPUTS.items():
        v = data.get(name)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(f'{name} must be a finite number')
        if not lo <= v <= hi:
            raise ValueError(f'{name} must be between {lo} and {hi}')
        out[name] = float(v)
    if out['DATA_F'] > out['DATA_R']:
        raise ValueError('DATA_F cannot exceed DATA_R')
    return out


def predict(inp):
    x = build_features(inp)
    X = MODEL['pd'].DataFrame([x])[MODEL['features']]
    t0 = time.perf_counter()
    proba = MODEL['model'].predict_proba(MODEL['scaler'].transform(X))[0]
    latency_ms = (time.perf_counter() - t0) * 1000.0
    # model.classes_ are label-encoded indices into the saved class names
    probs = {MODEL['classes'][int(c)]: float(p) for c, p in zip(MODEL['model'].classes_, proba)}
    pred = max(probs, key=probs.get)
    return {
        'source': 'model',
        'model_file': 'results/terf_model.joblib',
        'prediction': pred,
        'confidence': probs[pred],
        'probabilities': probs,
        'trust': {k: float(x[k]) for k in ('Direct_Trust', 'Energy_Trust', 'Control_Trust', 'Composite_Trust')},
        'features': {k: round(float(x[k]), 4) for k in MODEL['features']},
        'held_constant': sorted(MODEL['typical']),
        'latency_ms': round(latency_ms, 3),
    }


ROW_FIELDS = ('Node_ID', 'Time', 'Window', 'Cluster_ID', 'who_CH', 'Is_CH',
              'DATA_R', 'DATA_F', 'DATA_D', 'ADV_S', 'JOIN_S', 'SCH_S', 'SCH_R', 'Energy',
              'Direct_Trust', 'Energy_Trust', 'Control_Trust', 'Composite_Trust',
              'Suspicion_Score', 'Security_State', 'Attack_Type')


def predict_row(row):
    """Run TERF on one real dataset row, with every feature taken from that row."""
    df = MODEL['df']
    if df is None:
        raise LookupError('dataset not loaded on the server')
    if not 0 <= row < len(df):
        raise IndexError(f'row must be between 0 and {len(df) - 1}')
    rec = df.iloc[[row]]
    t0 = time.perf_counter()
    proba = MODEL['model'].predict_proba(MODEL['scaler'].transform(rec[MODEL['features']]))[0]
    latency_ms = (time.perf_counter() - t0) * 1000.0
    probs = {MODEL['classes'][int(c)]: float(p) for c, p in zip(MODEL['model'].classes_, proba)}
    pred = max(probs, key=probs.get)
    vals = rec.iloc[0]
    fields = {k: (vals[k].item() if hasattr(vals[k], 'item') else vals[k]) for k in ROW_FIELDS}
    split = ('test' if row in MODEL['test_rows'] else 'train') if MODEL['test_rows'] else None
    return {
        'source': 'model',
        'row': row,
        'split': split,
        'prediction': pred,
        'confidence': probs[pred],
        'probabilities': probs,
        'truth': fields['Attack_Type'],
        'correct': pred == fields['Attack_Type'],
        'fields': fields,
        'latency_ms': round(latency_ms, 3),
    }


class H(BaseHTTPRequestHandler):
    def _ok(self, data, ct='text/html; charset=utf-8', code=200, send_body=True):
        self.send_response(code)
        self.send_header('Content-Type', ct)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        if send_body:
            self.wfile.write(data)

    def _json(self, obj, code=200, send_body=True):
        self._ok(json.dumps(obj).encode(), ct='application/json; charset=utf-8', code=code, send_body=send_body)

    def do_HEAD(self):
        self._route(send_body=False)

    def do_GET(self):
        self._route(send_body=True)

    def do_POST(self):
        p = urllib.parse.urlparse(self.path).path
        if p != '/api/predict':
            return self._json({'error': 'not found'}, code=404)
        if not MODEL['ok']:
            return self._json({'error': 'model unavailable', 'detail': MODEL['error']}, code=503)
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            length = -1
        if length <= 0 or length > MAX_BODY:
            return self._json({'error': f'body must be 1-{MAX_BODY} bytes'}, code=400)
        try:
            inp = parse_input(self.rfile.read(length))
        except ValueError as e:
            return self._json({'error': str(e)}, code=400)
        try:
            self._json(predict(inp))
        except Exception as e:
            self._json({'error': 'prediction failed', 'detail': str(e)}, code=500)

    def _route(self, send_body=True):
        p = urllib.parse.urlparse(self.path).path
        try:
            if p in ('/', '/index.html'):
                self._ok(open(INDEX,'rb').read(), send_body=send_body)
            elif p in ('/wsn_attack_simulation.csv', '/data.csv', '/results/wsn_attack_simulation.csv'):
                if os.path.exists(DATA_CSV):
                    self._ok(open(DATA_CSV,'rb').read(), ct='text/csv; charset=utf-8', send_body=send_body)
                else:
                    self._ok(b'Dataset not found. Please run pipeline/01_simulate_wsn_traffic.py', code=404, send_body=send_body)
            elif p == '/terf_predictions.csv':
                meta = predictions_meta()
                if meta['fresh']:
                    self._ok(open(PRED_CSV,'rb').read(), ct='text/csv; charset=utf-8', send_body=send_body)
                else:
                    self._ok(meta['reason'].encode(), code=409, ct='text/plain; charset=utf-8', send_body=send_body)
            elif p == '/api/predict-row':
                if not MODEL['ok']:
                    return self._json({'error': 'model unavailable', 'detail': MODEL['error']}, code=503, send_body=send_body)
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                try:
                    row = int(q.get('row', [''])[0])
                except ValueError:
                    return self._json({'error': 'row must be an integer'}, code=400, send_body=send_body)
                try:
                    self._json(predict_row(row), send_body=send_body)
                except IndexError as e:
                    self._json({'error': str(e)}, code=400, send_body=send_body)
                except LookupError as e:
                    self._json({'error': str(e)}, code=503, send_body=send_body)
            elif p == '/api/benchmarks':
                try:
                    self._json(benchmarks(), send_body=send_body)
                except FileNotFoundError as e:
                    self._json({'error': str(e)}, code=404, send_body=send_body)
            elif p == '/api/predictions-meta':
                self._json(predictions_meta(), send_body=send_body)
            elif p == '/api/model-info':
                info = {'ok': MODEL['ok'], 'error': MODEL['error'], 'model_file': 'results/terf_model.joblib',
                        'inputs': list(SANDBOX_INPUTS)}
                if MODEL['ok']:
                    info.update({'features': MODEL['features'], 'classes': MODEL['classes'],
                                 'held_constant': MODEL['typical'], 'held_constant_source': MODEL['typical_source']})
                self._json(info, send_body=send_body)
            elif p == '/favicon.ico':
                self._ok(b'', code=204, send_body=send_body)
            else:
                self._ok(b'not found', code=404, send_body=send_body)
        except Exception as e:
            self._ok(('err '+str(e)).encode(), code=500, send_body=send_body)
    def log_message(self,*a): pass
if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv)>1 else 8000
    load_model()
    print('TERF console: http://localhost:%d' % port)
    print('TERF model: ' + ('loaded (%s)' % MODEL_PATH if MODEL['ok'] else 'unavailable, sandbox uses rule-based fallback (%s)' % MODEL['error']))
    pm = predictions_meta()
    print('TERF predictions: ' + ('up to date (%s rows, test accuracy %.2f%%)' % (pm['rows'], pm['test_accuracy'] * 100) if pm['fresh'] else 'unavailable: ' + pm['reason']))
    server = HTTPServer(('0.0.0.0', port), H)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nShutting down server...')
        server.server_close()
