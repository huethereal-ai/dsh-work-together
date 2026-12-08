# MAPC DSH bundle

This bundle adds the MAPC MCP server to DeepSeek Harness through the installed `@deepseek-ai/dsh-mcp-client` plugin.

## Local use

Start the MAPC cloud role from the repository root:

```powershell
python -m mapc.main --role CLOUD --transport streamable-http --host 127.0.0.1 --port 8000
```

Install this bundle directory in the Harness profile. The bundle then exposes the MAPC server under the `mapc` server name.

The default endpoint is `http://127.0.0.1:8000/mcp`. Change the endpoint in `cordis.patch.yml` before installation when the server is deployed elsewhere. Production deployments should use an authenticated HTTPS endpoint.
