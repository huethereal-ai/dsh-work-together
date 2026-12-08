# MAPC Phase 1 cloud probe — RUN `MAPC-P1-20261207T021040Z-c99e51`

**Status: BLOCKED** on the public HTTPS entry.

The authenticated, read-only Streamable HTTP MCP probe is implemented and verified on
`127.0.0.1:8765`, including a production-like nginx TLS vhost tested with a self-signed
certificate and real `dsh headless` A/B calls.  It is **not reachable by external A/B**
because this host has no TLS listener on 443, no certificate covering
`huethereal.vip` or `8.137.163.206`, and the current account cannot install either.

The existing HTTP site (`django-tunnel` → `127.0.0.1:8080`) was not modified.

## What is here

| Path | Purpose |
|---|---|
| `RUN_ID` | `MAPC-P1-20261207T021040Z-c99e51` |
| `probe.py` | Read-only MCP Streamable HTTP server (`ping` only), SHA-256 in `run_meta.json` |
| `config/identities.json` | SHA-256 token hashes, aliases A / B / A-EXPIRED, expiry |
| `secrets/A.token`, `secrets/B.token`, `secrets/A-EXPIRED.token` | Plaintext test tokens, mode 0600 |
| `logs/probe.jsonl` | One JSON line per HTTP request + tool call; no token / Authorization value |
| `logs/probe.out` | uvicorn stdout |
| `evidence/` | Preflight, reproducible verification, real Harness runs |
| `nginx/mapc-mcp.conf` | Production 443 vhost (adds only `/mcp` + OAuth metadata) |
| `nginx/install-mapc-https.sh` | Root installer; validates SAN, key match, `nginx -t`, reload |
| `nginx/nginx-local-test.conf` | Unprivileged 8443 self-signed test vhost used for evidence |
| `bin/verify_probe.py` | Re-runs the 20 HTTP/TLS checks |
| `bin/restart_probe.sh` | Restart loopback probe |
| `bin/revoke_tokens.sh` | Expire tokens, stop probe, shred plaintext tokens, log cleanup |

## Current runtime

```text
probe:  127.0.0.1:8765  (loopback only)
nginx:  system instance 0.0.0.0:80 (existing site, unchanged); no 443
test:   127.0.0.1:8443 / 8444 self-signed test vhosts (used for evidence, now stopped)
dsh:    0.0.0.0:3081 (DSH LAN Guard, private CA, web UI only)
```

The probe is left running on loopback so an unblocked HTTPS vhost can be attached
without rebuilding it.

## Why BLOCKED (exact missing items)

1. `ss -tln` has **no 443 listener**; `curl https://huethereal.vip/` exits 7.
2. No certificate for `huethereal.vip` or IP `8.137.163.206`:
   `/etc/letsencrypt` absent, `certbot`/`acme.sh` absent, no cert files for the domain.
3. No root: `sudo -n true` → “a password is required”; `CapEff=0`;
   `net.ipv4.ip_unprivileged_port_start=1024`.  Cannot bind 443 or write `/etc/nginx`.
4. DNS resolves correctly (`huethereal.vip → 8.137.163.206`), but HTTP-01 is not usable:
   the existing nginx `/` proxies to the frps tunnel and its webroot is not writable.
   No DNS-01 API credential is available.
5. The only existing HTTPS listener (DSH LAN Guard on 3081) uses a **private CA** and a
   leaf SAN of `172.18.22.79` / `127.0.0.1`; it is the DSH Web UI, not `/mcp`, and cannot
   be validated by A/B for the public host.

## Unblock in one step

Obtain a certificate whose SAN covers the public host (preferred:
`huethereal.vip`, optionally `www.huethereal.vip`; if using the IP, SAN must include
`8.137.163.206`) and run as root:

```bash
cd /home/huethereal/mapc-phase1/nginx
sudo ./install-mapc-https.sh /path/to/fullchain.pem /path/to/privkey.pem huethereal.vip
```

The script checks SAN and key match, installs `/etc/nginx/sites-available/mapc-mcp`,
runs `nginx -t`, and reloads nginx.  It does not touch `django-tunnel`.

Then verify from the cloud host and from A/B:

```bash
curl -sS -D- -o /dev/null https://huethereal.vip/mcp \
  -H 'Authorization: Bearer <token>' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"probe","version":"1"}}}'
# expect 200, content-type: text/event-stream, mcp-session-id, x-mapc-identity
```

If a certificate cannot be issued for this host, the alternative is an explicitly
authorized temporary tunnel (Cloudflare Quick Tunnel or equivalent) terminating TLS in
front of `127.0.0.1:8765`.  This was **not** used without approval because it introduces
a third-party dependency and a hostname other than `huethereal.vip`.

## A/B credentials

Two separate client identities exist server-side:

- `A` — expires `2026-12-07T06:10:43Z`
- `B` — expires `2026-12-07T06:10:43Z`
- `A-EXPIRED` — expiry test only, already expired at `2026-12-07T01:10:43Z`

They have **not** been delivered to A/B because no public HTTPS URL exists.  Tokens are
plaintext only in `secrets/*.token` (0600) and hashes only in `config/identities.json`
(0600).  The DSH MCP client configuration shape is:

```yaml
- insert:
    - id: mcp-mapc
      name: '@deepseek-ai/dsh-mcp-client'
      config:
        serverName: mapc
        transport: streamable-http
        url: https://huethereal.vip/mcp
        headers:
          Authorization: !!js '`Bearer ${process.env.MAPC_TOKEN}`'
        failOnStartupError: true
```

`A` and `B` use separate tokens, so the log alias distinguishes them.  If the
coordinator's original `validation/probe.py` is used instead and it still accepts only a
single Bearer value, then A/B sharing one token can only demonstrate multi-client
connectivity, not per-client identity.  This probe implements per-client aliases.

## Log correlation

Every HTTP request line in `logs/probe.jsonl` contains:

```text
ts_utc, run_id, request_id (also X-Request-ID response header),
alias (also X-Mapc-Identity), token_present, auth_result,
method, path, status, session_id (Mcp-Session-Id), mcp_protocol_version,
remote, forwarded_for, host, user_agent, response_content_type
```

Tool calls add `event=tool_call` with the same `request_id` and `alias`.  A/B should
report their alias plus UTC time, `X-Request-ID`, or `Mcp-Session-Id`; the cloud log is
matched by any of those.  Authorization values, bearer tokens, and keys are never
written to the log.  The nginx access log is status/remote/time only.

Example:

```bash
grep 'req-6228059cd2974dd5' /home/huethereal/mapc-phase1/logs/probe.jsonl
```

## Verified and not verified

Verified locally (20 checks, see `evidence/verification.md`):

- missing / wrong / expired Bearer → 401 with `WWW-Authenticate`;
- A and B initialize, `tools/list`, `tools/call ping` over loopback HTTP and through the
  production-like nginx TLS vhost;
- B token on A's `Mcp-Session-Id` → 404 session not found;
- SSE `content-type: text/event-stream` preserved through nginx;
- real `dsh headless` A and B discovered and called `mcp__mapc__ping` over HTTP and TLS
  (local harness, not external A/B);
- no token / Authorization value in logs or evidence.

Not verified:

- public `https://huethereal.vip/mcp` with a certificate A/B trust;
- real A/B devices from their own machines;
- Aliyun security-group ingress for 443;
- revocation (deferred until the test window closes).

## Cleanup

After A/B finish (or when aborting):

```bash
cd /home/huethereal/mapc-phase1
./bin/revoke_tokens.sh --yes
```

This expires both identities, stops the probe, shreds `secrets/*.token`, and appends the
result to `logs/cleanup.log`.  The test nginx instances on 8443/8444 were evidence only and are already stopped.

Phase 1 scope is the ping probe only.  Task / report / knowledge-version closure remains
untested.
