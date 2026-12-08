"""Run from this directory using the isolated venv interpreter on Windows."""
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, ProxyHandler, Request

ROOT = Path(__file__).resolve().parent
RUN = ROOT / '.run'
RUN.mkdir(exist_ok=True)
TMP = RUN / 'tmp'
TMP.mkdir(exist_ok=True)
with socket.socket() as s:
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
url = f'http://127.0.0.1:{port}/mcp'
env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('DSH_', 'DEEPSEEK_'))}
env.update(DSH_HOME=str(RUN / 'dsh'), TEMP=str(TMP), TMP=str(TMP), PHASE1_PYTHON=sys.executable,
           PHASE1_PROBE=str(ROOT / 'probe.py'), PHASE1_URL=url, PHASE1_TOKEN=secrets.token_urlsafe(32))
http = build_opener(ProxyHandler({}))
with subprocess.Popen([sys.executable, str(ROOT / 'probe.py'), '--http-port', str(port)], env=env) as srv:
    try:
        for label, headers in [('missing', {}), ('wrong', {'Authorization': 'Bearer invalid'})]:
            for _ in range(100):
                if srv.poll() is not None:
                    raise RuntimeError('HTTP server exited')
                try:
                    with http.open(Request(url, data=b'{}', headers=headers), timeout=2):
                        raise RuntimeError('Unexpected success without valid token')
                except HTTPError as err:
                    if err.code != 401:
                        raise
                    print(f'{label}: {err.code}', flush=True)
                    break
                except URLError:
                    time.sleep(.1)
            else:
                raise RuntimeError('HTTP readiness timeout')
        proc = subprocess.run([shutil.which('dsh.cmd'), 'headless', '--patch', str(ROOT / 'phase1.yml'),
                               '--approval-policy', 'never', 'phase1'], cwd=ROOT, env=env, capture_output=True,
                              encoding='utf-8', errors='replace', timeout=90)
        text = (proc.stdout + '\n' + proc.stderr).replace(env['PHASE1_TOKEN'], '<redacted>')
        (RUN / 'cli.log').write_text(text, encoding='utf-8')
        print('CLI exit:', proc.returncode)
        rows = [json.loads(line.split('PHASE1 ', 1)[1]) for line in text.splitlines() if 'PHASE1 {' in line]
        for row in rows:
            print(json.dumps(row))
        if {r['name'] for r in rows} != {'mcp__phase1stdio__ping', 'mcp__phase1http__ping'} or not all(
            r['discovered'] and len(r['results']) == 1 and r['results'][0]['result']['isError'] is False and
            any(b.get('text') == 'pong' for b in r['results'][0]['result']['content']) for r in rows
        ):
            raise RuntimeError('Missing successful tool results; inspect .run/cli.log')
    finally:
        srv.terminate()
