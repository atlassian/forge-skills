# Reachability: how Jira reaches the agent

Jira (Atlassian's cloud) calls the agent at `AGENT_BASE_URL` over the public internet, HTTPS only. The agent must answer at that URL from outside the developer's network. There are two ways to get there; pick by where the developer works and who will use the agent.

| | Quick tunnel (`cloudflared` / `ngrok`) | Hosted (`hosted`) |
|---|---|---|
| What it is | a process on the laptop opens an outbound connection to a tunnel provider, which gives a public URL | the agent runs on any HTTPS host the developer controls: the company's cloud, Cloud Run, Fly.io, Render, a VM behind a load balancer |
| Setup | one command (`dev_tunnel.py`) | a container or process deploy, outside this skill |
| URL | changes on every restart → deploy the Forge app again each time | stable → deploy once |
| Corporate firewall | often blocked: cloudflared needs outbound TCP/UDP **7844** to Cloudflare; ngrok needs 443 to its edge and is blocked by category on many firewalls (Fortinet, Zscaler); TLS inspection can break both | only needs the host to accept inbound HTTPS, which is normal for any web service |
| Company policy | sends Jira data to a laptop through a third party; many security teams forbid it | the usual review for a new internal service |
| Use for | phase 5 on a personal machine or open network, on a test or demo site | phase 5 on a corporate network; **always** for phase 6 and anyone else using it |

## Decide

1. `detect_env.py` reports the `tunnel` row. `blocked` means outbound 7844 (cloudflared) or the ngrok edge is closed from this network: do not fight it, switch to `hosted`, or try the other tunnel tool once.
2. On a company laptop, even when the tunnel row is `ok`, ask the developer whether their security policy allows quick tunnels. If unsure, use `hosted`; the policy question is theirs to answer, and on a site with real data it usually rules tunnels out.
3. Anything other people will use (phase 6) is `hosted`.

## Tunnel (phase 5)

```bash
python3 SKILL_DIR/scripts/dev_tunnel.py --project PROJECT_DIR --environment production --port <agent port>   # run in the background
```

It starts the tunnel, waits for the URL, then **proves it from outside**: an unauthenticated POST to `<url>/a2a/json-rpc` must return 401 from the agent (`AUTH_MODE=fit`). It resolves the tunnel host through public DNS-over-HTTPS when local DNS has not caught up yet (seen on macOS: the URL works, `curl` says "could not resolve host" for a minute). Only then does it write `forge-app/.env.production`. If the tunnel dies, restart it and **deploy again**: the old URL is baked into the app.

## Hosted (phase 5 on corporate networks, phase 6)

1. Deploy the agent like any small web service. Python: `pip install -r requirements.txt && python -m app.main` behind HTTPS (the platform terminates TLS). Set `AUTH_MODE=fit`, `FORGE_APP_ID`, `PORT` from the platform, and `DATA_DIR` on a persistent volume if you keep the file store.
2. Verify and save it: `python3 SKILL_DIR/scripts/dev_tunnel.py --project PROJECT_DIR --verify https://<host> --environment production`. Same outside check (401 without a token), then it writes `.env.production`.
3. Deploy the Forge app once. A later hostname change is a new deploy that installed sites may have to approve, so choose the final hostname now.

Checks that apply to any host:

- **Inbound**: Jira's calls come from Atlassian's cloud, not from the developer's network. If the host restricts inbound traffic by IP, allow Atlassian's published ranges (https://ip-ranges.atlassian.com/) and confirm with the install event in the agent log; do not rely on IP filtering for security, the invocation token is the control.
- **TLS**: a publicly trusted certificate. Self-signed or company-internal CAs fail.
- **No auth wall in front**: SSO proxies (IAP, Zscaler Private Access, basic auth) in front of `/a2a/json-rpc` and `/atlassian/lifecycle` block Jira. The agent authenticates every call itself with the Forge Invocation Token.
- **Timeouts**: `SendMessage` and lifecycle events must answer within seconds (event triggers time out at 5 s with 4 retries); streaming replies need the proxy to allow long-lived responses and not buffer `text/event-stream`.
- **Outbound from the agent**: the agent calls `api.atlassian.com` (Jira reads with the user's token) and the Forge JWKS at `forge.cdn.prod.atlassian-dev.net`. A locked-down egress proxy must allow both.

## Symptoms

| Symptom | Meaning |
|---|---|
| cloudflared prints no URL within a minute | outbound 7844 blocked → `hosted` or ngrok |
| `dev_tunnel.py`: HTTP 502/530 | tunnel up, nothing listening on the local port → start the agent or fix `--port` |
| `--verify`: HTTP 200 without a token | agent runs with `AUTH_MODE=none` → restart with `fit` before deploying |
| `--verify`: 401 but Jira calls never reach the agent log | Forge app deployed before the URL changed → deploy again; or an inbound filter drops Atlassian's calls |
| Calls reach the log, Jira shows an error | see `troubleshooting.md` (audience, timeouts, stream not closed) |
