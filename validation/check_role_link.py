"""Run a two-process HTTPS role/config smoke test with an ephemeral certificate."""
from pathlib import Path
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading

script = Path(__file__).with_name('role_link.py').resolve()
with tempfile.TemporaryDirectory(prefix='mapc-role-') as folder:
    root = Path(folder)
    (root / 'req.cnf').write_text('[req]\ndistinguished_name=dn\n[dn]\n', encoding='ascii')
    subprocess.run(['openssl', 'req', '-config', 'req.cnf', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1', '-subj', '/CN=localhost', '-addext', 'subjectAltName=IP:127.0.0.1', '-keyout', 'key.pem', '-out', 'cert.pem'], cwd=root, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, MAPC_PROBE_TOKEN=secrets.token_hex(32))
    for role in ['cloud', 'agent']:
        (root / (role + '.ini')).write_text(f'[runtime]\nrole={role}\n[link]\nport={port}\ncert=cert.pem\nkey=key.pem\nca=cert.pem\n', encoding='utf-8')
    server = subprocess.Popen([sys.executable, script, 'cloud.ini'], cwd=root, env=env, stdout=subprocess.PIPE, text=True)
    timer = threading.Timer(15, server.kill)
    timer.start()
    try:
        if server.stdout.readline().strip() != 'READY':
            raise RuntimeError('cloud startup failed')
        for token, code, prefix in [(env['MAPC_PROBE_TOKEN'], 0, '200 '), (secrets.token_hex(32), 1, '401 ')]:
            result = subprocess.run([sys.executable, script, 'agent.ini'], cwd=root, env=dict(env, MAPC_PROBE_TOKEN=token), capture_output=True, text=True, timeout=6)
            if result.returncode != code or not result.stdout.startswith(prefix):
                raise RuntimeError(f'unexpected heartbeat result: {result.returncode} {result.stderr}')
            print('heartbeat', prefix.strip())
    finally:
        timer.cancel()
        server.terminate()
        server.wait(timeout=5)
        server.stdout.close()
