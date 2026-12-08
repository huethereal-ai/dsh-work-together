"""Read-only MCP tool. HTTP mode requires an ephemeral bearer token."""
import argparse
import hmac
import os

from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from starlette.responses import PlainTextResponse
import uvicorn

server = MCPServer('phase1-probe')


@server.tool(annotations=ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False))
def ping() -> str:
    """Return pong to verify the MCP connection."""
    return 'pong'


def serve_http(port: int) -> None:
    token = os.environ['PHASE1_TOKEN']
    if not token:
        raise ValueError('PHASE1_TOKEN must be nonempty')
    expected = b'Bearer ' + token.encode('ascii')
    app = server.streamable_http_app()

    async def authenticated(scope, receive, send):
        if scope['type'] == 'http':
            headers = [v for k, v in scope['headers'] if k == b'authorization']
            if len(headers) != 1 or not hmac.compare_digest(headers[0], expected):
                response = PlainTextResponse('Unauthorized', 401, headers={'WWW-Authenticate': 'Bearer'})
                await response(scope, receive, send)
                return
        await app(scope, receive, send)

    uvicorn.run(authenticated, host='127.0.0.1', port=port, access_log=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--http-port', type=int)
    args = parser.parse_args()
    if args.http_port is None:
        server.run('stdio')
    else:
        serve_http(args.http_port)
