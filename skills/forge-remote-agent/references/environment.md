# Phase 2: environment

`scripts/detect_env.py --project PROJECT_DIR --write-state` checks every row below and prints the fix for each blocking one. It is read-only. Ask before installing anything, and prefer the developer's own package manager.

| Row | Needed for | Requirement | Fix |
|---|---|---|---|
| `node` | Forge CLI, TypeScript agent | a Node that Forge CLI 16 accepts: **>= 24.22.1**, >= 22.23.4, or >= 26.12.1 (22.21 is refused) | the scripts find one on PATH or in `~/.nvm/versions/node` by themselves (no `nvm use`, which does not survive between an agent's shell calls). None found: `nvm install 24` |
| `npm` | installs | ships with Node | |
| `forge` | register, deploy, install | Forge CLI 16+ installed **under that Node** (each Node has its own global packages) | ask first, then `forge_run.py --project PROJECT_DIR install-cli` |
| `forge_login` | every Forge call and the smoke scripts | `forge_run.py whoami` succeeds | API token from https://id.atlassian.com/manage-profile/security/api-tokens saved in a file only the developer can read; then `state.py set credentials.email="<email>" credentials.token_file="<path>"`. Every script reads it from there (or from `FORGE_EMAIL` / `FORGE_API_TOKEN`). `forge login` in the developer's own terminal also works for the CLI |
| `developer_space` | register | at least one Developer Space | ask first, then `forge_run.py --project PROJECT_DIR raw -- developer-spaces create "<name>" --non-interactive` (creator becomes space admin and billing admin; a POC stays in the free tier) |
| `python` | Python agent | 3.10+ | https://www.python.org/downloads/ or `uv python install 3.12` |
| `agent_port` | the local agent | the port in `answers.agent_port` is free | set the suggested free port before scaffolding |
| `tunnel` | phase 5 | the tool is installed **and** this network lets it out | cloudflared: `brew install cloudflared` (macOS) or Cloudflare's downloads page; needs outbound 7844. ngrok: https://ngrok.com/download + `ngrok config add-authtoken`; needs outbound 443 to its edge. `blocked` → [reachability](reachability.md) |
| `site` | phase 5 | `https://<answers.site>/status` answers 200 (Rovo itself cannot be checked by API: look for "Ask Rovo" in Jira) | none yet: `forge_run.py --project PROJECT_DIR raw -- site provision --non-interactive` for a free demo site (ask first; 5 to 10 minutes; re-run to see the URL once ready), then `state.py set answers.site=<name>.atlassian.net answers.site_kind=demo` |

## Notes

- `state.py` refuses to store a token itself (only `credentials.token_file`), and no script prints it.
- `detect_env.py --write-state` stores the result; phase 0 re-runs it when it is older than 7 days.
