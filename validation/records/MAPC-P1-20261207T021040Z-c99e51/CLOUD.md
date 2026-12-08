# MAPC Phase 1 cloud probe — RUN `MAPC-P1-20261207T021040Z-c99e51`

**Status: BLOCKED** — certificate issuance is done; the public 443 vhost is not deployed
because it needs root, and the Aliyun security-group/firewall state for 443 still needs a
final confirmation after that listener exists.

The read-only Streamable HTTP MCP probe is running on `127.0.0.1:8765`.  A public
**Let's Encrypt IP certificate for `8.137.163.206`** has been issued, staged, and tested
through a production-like nginx TLS vhost: `curl` validates with the system trust store,
and real `dsh headless` A/B clients discovered and called `ping` with no extra CA.

## Why the IP, not the domain

External requests carrying `Host: huethereal.vip` are answered by an ICP/备案 gate with
`HTTP 403` and `Server: Beaver`; external requests to the bare IP reach nginx (`200` during the ACME challenge, `502` when the tunnel upstream is offline).
The domain is therefore not usable for A/B, and the task's IP fallback is in effect:

```text
http://huethereal.vip/...      -> 403 Forbidden, Server: Beaver  (external)
http://8.137.163.206/...       -> nginx reachable (200 during challenge, 502 when upstream offline)
```

The existing HTTP site (`django-tunnel` → `127.0.0.1:8080`) was not modified; its
upstream is currently offline (502), as before.

## Certificate

| Field | Value |
|---|---|
| Type | Let's Encrypt short-lived **IP certificate** |
| SAN | `IP Address:8.137.163.206` (critical) |
| Issuer | `C=US, O=Let's Encrypt, CN=YE1` |
| Serial | `05A6F08510F67D8B28FEA71D0710F7DAC1AA` |
| Valid | `2026-12-07T01:29:21Z` – `2026-12-13T17:29:20Z` |
| Fullchain | `certs/ip-8.137.163.206/fullchain.pem` |
| Key | `certs/ip-8.137.163.206/privkey.pem` (0600) |
| Chain check | `openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt -untrusted ca.pem leaf.pem` → OK |
| Key match | certificate public key == private key public key |

Issued with `acme.sh` over HTTP-01.  The existing nginx port 80 vhost proxies
`/.well-known/acme-challenge/` to `127.0.0.1:8080`; a temporary challenge responder was
bound there only for issuance, then stopped.  No nginx change was made for issuance.

Two certificates were attempted:

- `huethereal.vip` — ACME HTTP-01 failed because the external ICP/Beaver gate returned 403.
- `8.137.163.206` — succeeded, SAN matches the IP, chain trusted by public roots.

## Missing admin action: nginx 443 deployment

`bind(0.0.0.0:443)` returns `PermissionError`; `sudo -n` says a password is required;
`CapEff=0`; `net.ipv4.ip_unprivileged_port_start=1024`.  The current account cannot write
`/etc/nginx` or bind 443.

As root, run:

```bash
cd /home/huethereal/mapc-phase1/nginx
sudo ./install-mapc-https.sh \
  /home/huethereal/mapc-phase1/certs/ip-8.137.163.206/fullchain.pem \
  /home/huethereal/mapc-phase1/certs/ip-8.137.163.206/privkey.pem \
  8.137.163.206
```

The installer:

1. verifies the certificate SAN with `openssl -checkip`;
2. verifies certificate/private-key match;
3. copies the cert to `/etc/ssl/mapc/mapc.fullchain.pem` and key to
   `/etc/ssl/mapc/mapc.key` (0600);
4. installs `/etc/nginx/sites-available/mapc-mcp`, symlinks it into `sites-enabled`;
5. runs `nginx -t`, and only then `systemctl reload nginx`.

It adds only `https://8.137.163.206/mcp` (plus OAuth protected-resource metadata) and
returns 404 for other 443 paths.  It does not edit `django-tunnel` or the 80 vhost.

After deployment, verify from the host and from A/B:

```bash
curl -sS -D- -o /dev/null https://8.137.163.206/mcp \
  -H "Authorization: Bearer <A or B token>" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"probe","version":"1"}}}'
# expect 200, content-type: text/event-stream, mcp-session-id, x-mapc-identity
```

## Security group / host firewall

External TCP checks against `8.137.163.206:443` before the listener existed:

- 3 of 4 sampled external nodes: `Connection refused` (packets reached the host; no listener);
- 1 of 4: `Connection timed out`.

This strongly suggests the Aliyun security group already permits TCP 443, but it is not
conclusive.  `ufw status` and `iptables -S` need root; shell history shows an earlier
`ufw allow 443/tcp`, but the current live state is unverified.  After the vhost is
installed, re-run `check-host.net/check-tcp?host=8.137.163.206:443` and test from A/B.
If any A/B source times out while other regions connect, add the Aliyun security-group
ingress rule for TCP 443 from the A/B source addresses.

No Aliyun API/console credential was available on this host, so the security group could
not be read or changed from here.

## A/B credentials (generation 2)

Tokens were rotated when the resource URL changed to the IP:

| Alias | Purpose | Expires (UTC) | Delivered to client |
|---|---|---|---|
| `A` | client A | `2026-12-07T06:28:50Z` | **No** |
| `B` | client B | `2026-12-07T06:28:50Z` | **No** |
| `A-EXPIRED` | expiry test only | `2026-12-07T01:28:50Z` | n/a |

Hashes are in `config/identities.json` (0600); plaintext is only in `secrets/*.token`
(0600).  The tokens are scoped to `https://8.137.163.206/mcp`; they will not validate
against the old domain resource.  They have not been sent to A/B because the public 443
endpoint is not live yet.  If the admin deployment happens after the expiry, rotate again
before distribution.

DSH MCP client shape:

```yaml
- insert:
    - id: mcp-mapc
      name: '@deepseek-ai/dsh-mcp-client'
      config:
        serverName: mapc
        transport: streamable-http
        url: https://8.137.163.206/mcp
        headers:
          Authorization: !!js '`Bearer ${process.env.MAPC_TOKEN}`'
        failOnStartupError: true
```

## Runtime and versions

```text
probe:  127.0.0.1:8765  (loopback only, PID in run/probe.pid)
nginx:  0.0.0.0:80 existing HTTP site, unchanged; no 443
test:   127.0.0.1:8443 / 8445 temporary TLS vhosts used for evidence, now stopped
```

Python 3.12.3; MCP SDK 2.3.0 (venv `/home/huethereal/.venv-mapc`); uvicorn 0.55.0;
Node v24.23.0; DSH 0.2.2-rc.5; nginx 1.24.0; OpenSSL 3.0.13.
`probe.py` SHA-256 `800ce7c0ba68579116b653677c8614deda387dc5a2a056a90d6f20a065ad51d0`.

There was no project copy of `validation/probe.py` on this host; the current file is a
compatible implementation against MCP SDK 2.3.0.  It supports separate A/B Bearer values
and aliases.  If the coordinator supplies the original probe and it only recognizes one
Bearer, A/B sharing that token can demonstrate only multi-client connectivity, not
per-client identity.

## Log correlation

`logs/probe.jsonl` has one JSON line per HTTP request:

```text
ts_utc, run_id, request_id (X-Request-ID), alias (X-Mapc-Identity),
token_present, auth_result, method, path, status,
session_id (Mcp-Session-Id, if used), mcp_protocol_version,
remote, forwarded_for, host, user_agent, response_content_type
```

Tool calls add `event=tool_call` with the same `request_id` and `alias`.  Correlate by
`request_id`, or `alias + UTC`.  DSH 2.x modern calls may omit `Mcp-Session-Id`.
Authorization values, bearer tokens, and keys are not written to logs or evidence.

## Tested / not tested

Tested:

- 20 checks through the loopback and a production-like nginx TLS vhost with the trusted
  IP certificate: missing/wrong/expired → 401; A/B initialize/list/ping; cross-token
  session → 404; SSE preserved; system trust validated without `--cacert`.
- Real `dsh headless` A/B discovered and called `mcp__mapc_a_ip__ping` /
  `mcp__mapc_b_ip__ping` through nginx TLS with the public IP certificate and no extra CA
  (local test shim mapped the dial address to 127.0.0.1 while keeping IP verification).
- Domain-vs-IP external behavior (403 `Beaver` vs 200).
- No token/Authorization leakage in logs/evidence/config/nginx artifacts.

Not tested:

- public `https://8.137.163.206/mcp` on TCP 443 (vhost not installed);
- real A/B machines (no public 443 endpoint yet);
- final Aliyun security-group / host-firewall state for 443;
- credential revocation (deferred until the test window closes).

## Cleanup

After A/B finish (or when aborting):

```bash
cd /home/huethereal/mapc-phase1
./bin/revoke_tokens.sh --yes
```

This expires both identities, stops the probe, shreds `secrets/*.token`, and records the
result in `logs/cleanup.log`.  The short-lived certificate expires on
`2026-12-13T17:29:20Z`; no renewal cron was installed.

Phase 1 scope is the ping probe only.  Task / report / knowledge-version closure remains
untested.
