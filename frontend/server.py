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
"""
import json, math, os, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, 'index.html')
DATA_CSV = os.path.abspath(os.path.join(HERE, '..', 'results', 'wsn_attack_simulation.csv'))
MODEL_PATH = os.path.abspath(os.path.join(HERE, '..', 'results', 'terf_model.joblib'))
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
        })
    except Exception as e:  # missing packages or model file: console uses its rule-based fallback
        MODEL.update({'ok': False, 'error': f'{type(e).__name__}: {e}'})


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
    server = HTTPServer(('0.0.0.0', port), H)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nShutting down server...')
        server.server_close()
