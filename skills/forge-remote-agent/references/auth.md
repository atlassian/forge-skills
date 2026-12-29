# Auth: who may call the agent, and as whom the agent calls Jira

## Inbound: Forge Invocation Token (FIT)

Every request from Jira (A2A calls and lifecycle events) carries `Authorization: Bearer <FIT>`. The agent must verify it before reading the body:

| Check | Value |
|---|---|
| Signature | RS256, key from the JWKS at `https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json` (cache it, refetch on an unknown `kid`) |
| `iss` | `forge/invocation-token` |
| `aud` | `ari:cloud:ecosystem::app/<app id>`, the `app.id` in `manifest.yml` |
| `exp` | not expired (30 s leeway in the templates) |
| `app.id` | equals the same app ARI (Forge asks remotes to check it against a trusted value, not just trust the token) |

Useful claims after verification: `app.installationId` (an ARI, one per site install; changes on reinstall, so key your data on it and plan for remapping), `context.cloudId`, `app.apiBaseUrl` (base for Jira REST calls), `app.environment`, `principal` (the invoking user's account id). The templates scope tasks to `installationId`, so one site can never read another site's task.

`AUTH_MODE=none` disables all of this for local tests. The skill refuses to deploy while it is set.

## Outbound: calling Jira

| Header | Acts as | Sent on | Use for |
|---|---|---|---|
| `x-forge-oauth-user` | the user who invoked the agent | message and task requests | **Default.** Reading work items and anything else for the task. Respects that user's permissions. |
| `x-forge-oauth-system` | the app's system user | all requests | Setup-time reads (fields, schemes) and writes you want attributed to the app. Never to read data for a user: it can see more than they can. |

Call `{app.apiBaseUrl}/rest/api/3/...` (or `https://api.atlassian.com/ex/jira/{cloudId}/rest/api/3/...`) with `Authorization: Bearer <token>`. Tokens currently live about 4 hours and are limited to the manifest scopes; new scopes need a redeploy plus a customer upgrade. Never log or persist these tokens.

## Data rules from the remote-agent guide

- The agent may reason only about data the invoking user can access: fetch with the user token, or ask the user (`TASK_STATE_INPUT_REQUIRED`).
- Do not share memory across contexts unless that memory is per user and permission-checked.
- A site that has not finished setup gets `TASK_STATE_AUTH_REQUIRED` with a message telling the user to ask an admin (`TENANT_SETUP_REQUIRED=true` in the templates demonstrates this).
- Anything passed through a browser redirect for tenant or account mapping (`installationId`, `accountId`) must be signed, for example an HMAC-signed JWT with a secret kept in an encrypted Forge variable.
