"""Phase 1 only: select both roles from config and exchange a synthetic heartbeat."""
import configparser
import hmac
import http.client
import json
import os
import ssl
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


def main(path):
    cfg = configparser.ConfigParser(interpolation=None)
    if not cfg.read(path):
        raise ValueError('missing config')
    role = cfg['runtime']['role']
    token = os.environ['MAPC_PROBE_TOKEN']
    if len(token) < 32:
        raise ValueError('use a random probe-only token')
    port = cfg.getint('link', 'port')
    if role == 'agent':
        ctx = ssl.create_default_context(cafile=cfg['link']['ca'])
        conn = http.client.HTTPSConnection('127.0.0.1', port, context=ctx, timeout=4)
        try:
            conn.request('POST', '/api/v1/devices/heartbeat', b'{}', {'Authorization': 'Bearer ' + token})
            response = conn.getresponse()
            print(response.status, response.read(256).decode())
            return 0 if response.status == 200 else 1
        finally:
            conn.close()
    if role != 'cloud':
        raise ValueError('unknown role')

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.connection.settimeout(4)
            if self.path != '/api/v1/devices/heartbeat':
                return self.send_error(404)
            if not hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + token):
                return self.send_error(401)
            if self.headers.get('Content-Length') != '2' or self.rfile.read(2) != b'{}':
                return self.send_error(400)
            body = json.dumps({'role': 'cloud', 'test_only': True}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cfg['link']['cert'], cfg['link']['key'])
    with HTTPServer(('127.0.0.1', port), Handler) as server:
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        print('READY', flush=True)
        server.serve_forever()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
