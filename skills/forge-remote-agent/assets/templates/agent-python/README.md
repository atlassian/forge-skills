# {{AGENT_NAME}}: agent server (Python)

A remote A2A 1.0 agent for Jira. Jira reaches it through the Forge app in `../forge-app`.

| File | What it is |
|---|---|
| `app/agent.py` | **Your logic goes here.** The stub reads the invocation, optionally reads the work item with the user's permissions, and replies. |
| `app/a2a.py` | The JSON-RPC methods Jira calls: SendMessage, SendStreamingMessage, GetTask, SubscribeToTask, CancelTask. |
| `app/auth.py` | Forge Invocation Token verification (issuer, audience = your app, signature from the Forge JWKS, expiry). |
| `app/tasks.py` | In-memory task store and the one-open-task-per-context rule. |
| `app/jira.py` | Calls Jira as the invoking user with the `x-forge-oauth-user` token. |
| `app/installations.py` | Install and upgrade events, and the "site is set up" flag. |

## Run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
# run in the background, output appended to agent.log (the test scripts read it; >> keeps the install event across restarts):
AUTH_MODE=none .venv/bin/python -m app.main >> agent.log 2>&1 &     # local contract test only
AUTH_MODE=fit  .venv/bin/python -m app.main >> agent.log 2>&1 &     # everything else
```

`.env` was written by the scaffold; `scaffold.py --sync-app-id` fills in `FORGE_APP_ID`. Do not copy `.env.example` over it. Variables set on the command line (`AUTH_MODE`, `PORT`) win over `.env`. Default port: {{AGENT_PORT}}.

`AUTH_MODE=none` skips token checks and only belongs on your laptop. Every deployed test uses `AUTH_MODE=fit`.

## Production notes

Tasks live in memory, so a restart loses them while Jira keeps polling; use a durable store before real users depend on it. Respond to `SendMessage` within seconds and do the work in the background, as `app/a2a.py` does.
