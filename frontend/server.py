#!/usr/bin/env python3
"""TERF Security Operations Console server — serves the live WSN intrusion detection dashboard. Zero external deps.
Run: python3 frontend/server.py 8000   ->   open http://localhost:8000"""
import os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
import urllib.parse
INDEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'index.html')
DATA_CSV = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results', 'wsn_attack_simulation.csv'))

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

    def do_HEAD(self):
        self._route(send_body=False)

    def do_GET(self):
        self._route(send_body=True)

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
            elif p == '/favicon.ico':
                self._ok(b'', code=204, send_body=send_body)
            else:
                self._ok(b'not found', code=404, send_body=send_body)
        except Exception as e:
            self._ok(('err '+str(e)).encode(), code=500, send_body=send_body)
    def log_message(self,*a): pass
if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv)>1 else 8000
    print('TERF console: http://localhost:%d' % port)
    server = HTTPServer(('0.0.0.0', port), H)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nShutting down server...')
        server.server_close()
