# Platform facts this skill depends on

Each fact has a source and the date it was last checked. When you observe something different, trust the observation and record it in `TESTING.md` → "Skill feedback".

| Fact | Value | Source | Checked |
|---|---|---|---|
| A2A version for Jira remote agents | 1.0 only | developer changelog ("rovo:agentConnector … GA … Only A2A 1.0 is supported"); manifest enum still lists `0.3` | 2026-12-02 |
| `productContexts` | schema: `jira`, `confluence`; docs: Jira | @forge/manifest 13.9.1 schema; remote-agents guide | 2026-12-02 |
| Agent name | 1 to 30 characters | @forge/manifest 13.9.1 schema, enforced by its validator | 2026-12-02 |
| Remote key | at most 23 characters, `[a-zA-Z0-9_-]` | @forge/manifest 13.9.1 schema | 2026-12-02 |
| Required scopes | `read:jira-work`; plus `read:app-user-token` / `read:app-system-token` for the token headers | remote-agents guide manifest example | 2026-12-02 |
| FIT issuer / audience / JWKS | `forge/invocation-token` / `ari:cloud:ecosystem::app/<id>` / `https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json`; also check `app.id` | Forge Remote "essentials" (updated 2026-11-25) | 2026-12-02 |
| FIT claims | `app.installationId` (an ARI, changes on reinstall), `app.apiBaseUrl`, `app.environment.type`, `app.installation.contexts[].cloudId`, `context.cloudId`, `principal` | Forge Remote "essentials" | 2026-12-02 |
| Event trigger calls to the remote | 5 s timeout, 4 retries: answer fast, handle repeats | Forge Remote "essentials" | 2026-12-02 |
| Isolated Cloud | FIT `icLabel` means a different JWKS; not handled by the POC | Forge Remote "essentials" | 2026-12-02 |
| Token TTL | about 4 hours (remote-agents guide); system token at least 2 hours (Forge Remote "essentials") | both | 2026-12-02 |
| Manifest variables | read from the shell at lint/deploy time (`${VAR}` with `environment.variables`) | observed with Forge CLI 13.5.0 | 2026-12-02 |
| Forge CLI Node versions | `^22.23.4 \|\| ^24.22.1 \|\| >=26.12.1` (16.0.0 to 16.2.0); the CLI refuses to start otherwise | `npm view @forge/cli engines`, observed refusal on Node 22.21.0 | 2026-12-23 |
| Forge credentials without a TTY | `FORGE_EMAIL` + `FORGE_API_TOKEN` env vars work for every command used here | observed, Forge CLI 16.2.0 | 2026-12-23 |
| Developer Space creation | `forge developer-spaces create "<name>" --non-interactive` works without prompts; register takes `-s <id> -y` | observed, Forge CLI 16.2.0 | 2026-12-23 |
| Demo site | `forge site provision`: 90 days, one per developer, enterprise Jira/Confluence/JSM with Rovo; install with `forge install --demo-site` (not combinable with `--site`) | "Provision a demo development site"; observed 2026-12-23 (site ready in under 10 min, Rovo Chat present) | 2026-12-23 |
| Rovo eligibility | not activated for organizations whose admin uses a generic email domain; free Cloud developer sites have no Rovo | Atlassian community answers citing "What is Rovo?"; observed on a gmail-owned Standard trial org (Rovo credits listed, no Rovo Chat) | 2026-12-23 |
| First deploy of an agent connector | needs `--approve SYSTEM_USER_CHANGE_RULE`; lint reports it as `LINT_FAILED ... 1 approval requested` | observed, Forge CLI 16.0.0 and 16.2.0 | 2026-12-23 |
| Agent configuration state (EAP) | `configuration.supportsLifecycleState: true` on `rovo:agentConnector`; new installs start NEVER_CONFIGURED (agent inactive: no invocation, Rovo Chat shows "isn't ready"); report via `PUT https://api.atlassian.com/forge/installation/v1/{installationId}/agent/module/{moduleKey}/configuration-state` with the app system token and `x-cloudid`; states CONFIGURED, CONFIGURED_WITH_WARNINGS, NOT_CONFIGURED (not as first state) | "Agent Configuration State API" (updated 2026-12-17); observed 2026-12-23: 204 for CONFIGURED and NOT_CONFIGURED, gate holds both before and after | 2026-12-23 |
| Unconfigured agent and REST | assignment still returns 204 and the agent stays in `user/assignable/search`; Jira just does not invoke it | observed | 2026-12-23 |
| UI Kit `useForm` | no `reset()`; pass `defaultValues` and mount after loading | observed, @forge/react 12.6.2 | 2026-12-23 |
| `invokeRemote` | path appended to the remote baseUrl; 401 from the remote is reserved for token failures; non-2xx needs a JSON body | invokeRemote reference | 2026-12-23 |
| cloudflared egress | outbound TCP/UDP 7844 to Cloudflare's tunnel edge | Cloudflare One docs "Tunnel with firewall" | 2026-12-23 |
| Non-contributor invocations on non-production environments | may fail | rovo:agentConnector module reference | 2026-12-02 |
| Share by link | Developer console → Distribution; not for licensed or Marketplace-submitted apps; installer must be site admin | "Distribute your apps" | 2026-12-02 |
| preUninstall timeout | 55 s | remote-agents guide | 2026-12-02 |

Live sources:
- https://developer.atlassian.com/platform/forge/remote-agents-in-jira/
- https://developer.atlassian.com/platform/forge/manifest-reference/modules/rovo-agent-connector/
- https://developer.atlassian.com/platform/forge/distribute-your-apps/
- https://developer.atlassian.com/platform/forge/remote/essentials/
- https://developer.atlassian.com/platform/forge/provision-a-demo-development-site/
- https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-with-firewall/
- https://developer.atlassian.com/platform/forge/apis-reference/agent-configuration-state-api/
- https://a2a-protocol.org (spec)
