# MAPC DSH bundle

This bundle adds the MAPC MCP server to DeepSeek Harness through the installed `@deepseek-ai/dsh-mcp-client` plugin.

## Local use

Start the MAPC cloud role from the repository root:

```powershell
python -m mapc.main --role CLOUD --transport streamable-http --host 127.0.0.1 --port 8000
```

Install this bundle directory in the Harness profile. The bundle then exposes the MAPC server under the `mapc` server name.

The example endpoint is `http://127.0.0.1:18765/mcp`. Change the endpoint in `cordis.patch.yml` before installation when the server is deployed elsewhere. Port 18765 is an example to avoid conflicts with other local services. Production deployments should use an authenticated HTTPS endpoint.
