"""Test-only stdio fixture. Journal stays inside the per-run directory."""
import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from mcp.server import MCPServer

server = MCPServer('fault-fixture')
journal = Path(os.environ['LOCAL_MCP_JOURNAL'])

def record(event):
    with journal.open('a', encoding='utf8') as f:
        print(json.dumps(dict(utc=datetime.now(timezone.utc).isoformat(), event=event, pid=os.getpid())), file=f)

@server.tool()
def integer(value: int) -> int:
    """Return the supplied integer."""
    record('integer-entered')
    return value

@server.tool()
def fail() -> str:
    """Raise the fixture's test error."""
    record('fail-entered')
    raise ValueError('LOCAL_MCP_PLANNED_FAILURE')

@server.tool()
async def slow() -> str:
    """Wait eight seconds or until the transport cancels this request."""
    record('slow-start')
    try:
        await asyncio.sleep(8)
    except asyncio.CancelledError:
        record('slow-cancelled')
        raise
    record('slow-finished')
    return 'finished'

@server.tool()
def instance() -> int:
    """Return the PID of this fixture for restart verification."""
    record('instance')
    return os.getpid()

@server.tool()
def stop_fixture() -> str:
    """Exit only this stdio fixture to exercise client recovery."""
    record('self-exit')
    os._exit(42)

if __name__ == '__main__':
    server.run('stdio')
