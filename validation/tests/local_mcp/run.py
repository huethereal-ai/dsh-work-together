"""Collect headless output and the local fixture's journal, using a fresh run ID."""
from pathlib import Path
from datetime import datetime, timezone
import os
import shutil
import sys
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
out = ROOT / 'evidence/local_mcp' / stamp
out.mkdir(parents=True)
journal = out / 'fixture.jsonl'
journal.touch()
tmp = ROOT / '.run/local_mcp' / stamp / 'tmp'
tmp.mkdir(parents=True)
env = {k:v for k,v in os.environ.items() if not k.upper().startswith(('DSH_', 'DEEPSEEK_'))}
env.update(DSH_HOME=str(tmp.parent/'home'), TMP=str(tmp), TEMP=str(tmp), LOCAL_MCP_PYTHON=sys.executable,
           LOCAL_MCP_SCRIPT=str(HERE/'fixture.py'), LOCAL_MCP_JOURNAL=str(journal))
proc = subprocess.run([shutil.which('dsh.cmd'), 'headless', '--patch', str(HERE/'overlay.yml'),
                       '--approval-policy', 'never', 'local fixture'], cwd=HERE, env=env,
                      capture_output=True,encoding='utf8',errors='replace',timeout=150)
for name, text in [('stdout',proc.stdout),('stderr',proc.stderr)]:
    for key, replacement in [(str(ROOT),'<validation>'),(str(Path.home()),'<user-home>')]:
        text = text.replace(key, replacement)
    (out / f'{name}.txt').write_text(text,encoding='utf8')
(out/'exit.txt').write_text(str(proc.returncode)+'\n',encoding='utf8')
print(out.relative_to(ROOT))
