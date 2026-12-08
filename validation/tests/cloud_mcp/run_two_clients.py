"""Two real headless clients share the unmodified loopback probe. Windows, existing venv."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import secrets
import shutil
import socket
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
now = datetime.now(timezone.utc)
stamp = now.strftime('%Y%m%dT%H%M%S%fZ')
scratch = ROOT / '.run' / ('cloud-multi-' + stamp)
scratch.mkdir(parents=True, exist_ok=False)
with socket.socket() as sock:
    sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]
env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('DSH_', 'DEEPSEEK_'))}
env.update(P1_BARRIER=str(scratch), PHASE1_URL=f'http://127.0.0.1:{port}/mcp',
           PHASE1_TOKEN=secrets.token_urlsafe(32), TEMP=str(scratch), TMP=str(scratch))
cli = shutil.which('dsh.cmd')

def run(client):
    isolated = dict(env, DSH_HOME=str(scratch / client), P1_CLIENT=client)
    proc = subprocess.run([cli, 'headless', '--patch', str(HERE / 'two_clients.yml'), '--approval-policy', 'never', 'phase1'], cwd=HERE, env=isolated, capture_output=True, encoding='utf8', errors='replace', timeout=90)
    text = (proc.stdout + '\n' + proc.stderr).replace(env['PHASE1_TOKEN'], '<redacted>')
    rows = [json.loads(s.split('MULTI_EVIDENCE ', 1)[1]) for s in text.splitlines() if 'MULTI_EVIDENCE {' in s]
    return dict(client=client, exit=proc.returncode, rows=rows)

with subprocess.Popen([sys.executable, str(ROOT / 'probe.py'), '--http-port', str(port)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as server:
    try:
        for _ in range(150):
            if server.poll() is not None:
                raise RuntimeError('Fixture exited')
            try:
                with socket.create_connection(('127.0.0.1', port), timeout=.3):
                    break
            except OSError:
                time.sleep(.1)
        else:
            raise RuntimeError('Fixture not ready')
        with ThreadPoolExecutor(max_workers=2) as pool:
            clients = list(pool.map(run, 'AB'))
    finally:
        server.terminate()

def valid(c):
    if len(c['rows']) != 1:
        return False
    r, = c['rows']
    if not (r['client'] == c['client'] and r['peerReady'] and r['discovered'] and len(r['results']) == 1):
        return False
    call = r['call']
    reply, = r['results']
    return (call['id'] == 'p1-multi-' + c['client'] and call['name'] == 'mcp__cloudloop__ping' and call['arguments'] == '{}' and reply['callId'] == call['id'] and reply['result']['isError'] is False and any(b.get('text') == 'pong' for b in reply['result']['content']))

passed = all(valid(c) for c in clients) and len({c['rows'][0]['pid'] for c in clients}) == 2
out = HERE / ('P1-CLOUD-MULTI-01-' + stamp + '.json')
with out.open('x', encoding='utf8') as f:
    json.dump(dict(test='P1-CLOUD-MULTI-01', startedUTC=now.isoformat(), endedUTC=datetime.now(timezone.utc).isoformat(), python=platform.python_version(), mcp=version('mcp'), dsh=subprocess.check_output([cli,'--version'], env=dict(env, DSH_HOME=str(scratch/'A')), text=True).strip(), endpoint='127.0.0.1:<ephemeral>/mcp', clients=clients, passed=passed), f, indent=2)
print(out, 'PASS' if passed else 'FAIL')
sys.exit(0 if passed else 1)
