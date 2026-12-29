# {{AGENT_NAME}}: Forge app

This Forge app has no function code. It tells Jira that the agent exists (`rovo:agentConnector`), where it runs (`remotes`, whose URL comes from `AGENT_BASE_URL`), and which routes to call (`endpoint`): `/a2a/json-rpc` for A2A, `/atlassian/lifecycle` for install and upgrade events.

`AGENT_BASE_URL` is read from your shell when you lint or deploy, and copied into the deployed app. Keep one value per Forge environment in `.env.production` and `.env.production`, and run Forge through `./with-env.sh <environment>` so the right one is loaded. A new tunnel URL needs a new deploy.

| Task | Command |
|---|---|
| Validate the manifest offline (no login needed) | `npm install && npm run validate` |
| Lint with the Forge CLI | `./with-env.sh production forge lint` |
| Deploy | `./with-env.sh production forge deploy -e production` |
| Install on a site | `./with-env.sh production forge install -e production --product jira --site <site>.atlassian.net` |
| Pick up new scopes or modules | `./with-env.sh production forge install --upgrade -e production --product jira --site <site>.atlassian.net` |
| Platform-side errors | `forge logs -e production` (the agent's own log has the rest) |

Use `development` instead only for a private edit-deploy loop.
