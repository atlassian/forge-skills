# Phase 3: the Forge app

The Forge app is middleware with no function code: it registers the agent with Jira and tells Jira where the agent server lives. Generated in `PROJECT_DIR/forge-app/`.

## What the manifest declares

| Section | Why |
|---|---|
| `rovo:agentConnector` | The agent: name (30 characters at most), description, icon, conversation starters, `productContexts: [jira]`, `protocols.agent2Agent` with `version: "1.0"`, the JSON-RPC endpoint key, and `streaming`. |
| `endpoint: a2a-json-rpc` | Route `/a2a/json-rpc` on the remote. `auth.appUserToken` and `auth.appSystemToken` make Jira send `x-forge-oauth-user` / `x-forge-oauth-system` tokens with each call. |
| `trigger` + `endpoint: lifecycle-endpoint` | Install and upgrade events are POSTed to `/atlassian/lifecycle` on the agent, signed like every other call. |
| `remotes: agent-remote` | `baseUrl: ${AGENT_BASE_URL}`, filled in from the shell at deploy time. |
| `permissions.scopes` | `read:jira-work` (required for Jira agents, and lets the agent read work items), `read:app-user-token`, `read:app-system-token` (required for the two token headers). |
| `app.runtime` | Required by the schema even though the app runs no functions. |

## Register

```bash
cd PROJECT_DIR/forge-app && npm install && npm run validate      # offline schema check; no login needed
python3 SKILL_DIR/scripts/forge_run.py --project PROJECT_DIR raw -- developer-spaces list --non-interactive
#   none → ask first, then: ... raw -- developer-spaces create "<space name>" --non-interactive
python3 SKILL_DIR/scripts/forge_run.py --project PROJECT_DIR raw -- register "<agent name>" -s <space id> -y --non-interactive
python3 SKILL_DIR/scripts/scaffold.py --project PROJECT_DIR --sync-app-id    # app id → agent/.env FORGE_APP_ID + state
python3 SKILL_DIR/scripts/forge_run.py --project PROJECT_DIR lint            # records forge_lint
state.py test manifest_validate pass "manifest.yml is valid"
```

`forge lint` reports one approval (`SYSTEM_USER_CHANGE_RULE`), also after the first deploy; `forge_run.py lint` counts that as a pass. Any other finding is a real problem.

## AGENT_BASE_URL and environments

Forge reads `AGENT_BASE_URL` when it lints or deploys and bakes it into the deployment. `forge-app/.env.production` holds it; `dev_tunnel.py` writes it; `forge_run.py` loads it (humans can use `./with-env.sh production forge …`). A changed URL needs a new deploy.

## Deploy and install (phase 5)

```bash
python3 SKILL_DIR/scripts/forge_run.py --project PROJECT_DIR deploy
python3 SKILL_DIR/scripts/forge_run.py --project PROJECT_DIR install          # on answers.site
```

`deploy` stops with exit code 3 when Forge asks for an approval and prints what each rule means: tell the developer, then re-run with `--approve <RULE>`. The first deploy asks for `SYSTEM_USER_CHANGE_RULE` (users @mention the agent, not the app's system user); a scope change asks for `MAJOR_VERSION_RULE`. "We've detected new scopes … run forge install --upgrade" on a site without the app: ignore it.

`install` targets `answers.site`: `--site <site>`, or `--demo-site` when `answers.site_kind` is `demo` (that flag means the demo site of the account the CLI is logged in as; `site_smoke.py` confirms the cloudId afterwards), then waits up to 6 minutes for the install event in `agent/agent.log` and records `site.install_event`, the installation id and the configuration page URL. After a scope change on an existing install: `install --upgrade`.

Undo: `forge_run.py uninstall` (or `--all`). It stops the CLI once `install list` no longer shows the install; the CLI alone can wait 10+ minutes after the work is done. `forge_run.py reinstall` = uninstall + install, records `site.reinstall`.

For a company site (phase 6): `install --site <site>.atlassian.net`; see [private-distribution](private-distribution.md).

## Adding product UI later

Tenant mapping (an admin page with `useAsConfig: true`) and account linking (`jira:personalSettingsPage`) are the usual next modules. They are out of the POC; see [next-steps](next-steps.md).
