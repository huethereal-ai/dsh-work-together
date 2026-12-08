"""Command line launcher for MAPC MCP transports."""

from __future__ import annotations

import argparse

from .mcp_server import MapcService, build_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="MAPC MCP server")
    parser.add_argument("--role", choices=("AGENT", "CLOUD"), default="AGENT")
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    server = build_server(MapcService(args.role))
    if args.transport == "stdio":
        server.run(transport="stdio")
    else:
        # MCP SDK 2.x takes HTTP bind settings as transport-specific kwargs.
        server.run(
            transport="streamable-http",
            host=args.host,
            port=args.port,
            streamable_http_path="/mcp",
        )


if __name__ == "__main__":
    main()
