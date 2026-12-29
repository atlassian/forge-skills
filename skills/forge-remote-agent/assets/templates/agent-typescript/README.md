# {{AGENT_NAME}}: agent server (TypeScript)

A remote A2A 1.0 agent for Jira, on Node.js 22 with no web framework. Jira reaches it through the Forge app in `../forge-app`.

| File | What it is |
|---|---|
| `src/agent.ts` | **Your logic goes here.** The stub reads the invocation, optionally reads the work item with the user's permissions, and replies. |
| `src/a2a.ts` | The JSON-RPC methods Jira calls: SendMessage, SendStreamingMessage, GetTask, SubscribeToTask, CancelTask. |
| `src/auth.ts` | Forge Invocation Token verification (issuer, audience = your app, signature from the Forge JWKS, expiry). |
| `src/tasks.ts` | In-memory task store and the one-open-task-per-context rule. |
| `src/jira.ts` | Calls Jira as the invoking user with the `x-forge-oauth-user` token. |
| `src/installations.ts` | Install and upgrade events, and the "site is set up" flag. |

## Run

```bash
npm install
npm test
# run in the background, output appended to agent.log (the test scripts read it; >> keeps the install event across restarts):
AUTH_MODE=none npm start >> agent.log 2>&1 &     # local contract test only
AUTH_MODE=fit  npm start >> agent.log 2>&1 &     # everything else
```

`.env` was written by the scaffold; `scaffold.py --sync-app-id` fills in `FORGE_APP_ID`. Do not copy `.env.example` over it. Variables set on the command line (`AUTH_MODE`, `PORT`) win over `.env`. Default port: {{AGENT_PORT}}.

`AUTH_MODE=none` skips token checks and only belongs on your laptop. Every deployed test uses `AUTH_MODE=fit`.

## Production notes

Tasks live in memory, so a restart loses them while Jira keeps polling; use a durable store before real users depend on it. Respond to `SendMessage` within seconds and do the work in the background, as `src/a2a.ts` does.
