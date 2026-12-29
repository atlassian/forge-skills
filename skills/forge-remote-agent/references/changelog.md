# Changelog

Tell the developer about entries newer than the `skill_version` in their state file, and what they mean for an existing project.

## 0.4.0 (2026-12-23)

Refinement against the Agent Skills spec and best practices, and every hand-made step from the three clean-room runs turned into a script.

- Frontmatter: description cut to the 1,024-character limit (it was 1,232); `labels` moved into `metadata` (not a spec field). SKILL.md body is now an index: script table, checklist, one row per phase, rules (Auth details live in auth.md).
- New `forge_run.py`: every Forge call. Finds a compatible Node itself (no `nvm use`), reads credentials from `credentials.email` + `credentials.token_file` in state, loads `AGENT_BASE_URL`; `deploy` explains approval rules and exits 3; `install` waits for the install event and records the config page URL; `uninstall` stops a hanging CLI once the install is gone; `reinstall`; `install-cli`.
- New `agent_ctl.py` (setup, test, start/restart with `--auth` and `--env`, stop by pidfile, status; log always appended) and `cleanup.py` (this project only).
- `state.py`: `phase` refuses to enter a phase whose evidence is missing (`--force` to override); `set` validates answers (30-character name, demo site format, enums) and refuses to store tokens; one-line output.
- `detect_env.py` uses the same Node and credential logic; `site_smoke.py` / `build_smoke.py` read credentials from state and default the log path.
- `evals/`: three scenarios with expected behaviour and the reference runs, for maintainers.

Existing projects: `state.py set credentials.email=… credentials.token_file=…` once; then use the scripts in place of hand-typed Forge commands.

## 0.3.0 (2026-12-23)

- **Phase 8 (build)**, offered after the handoff, Python agent: `build_stage.py` adds the agent configuration lifecycle (`supportsLifecycleState`, Forge EAP), a UI Kit admin configuration page (`useAsConfig`) talking to the agent through `invokeRemote`, a real LLM tool loop (OpenAI-compatible; reads Jira as the invoking user; streams each step), and a completion comment written as the agent (`write:jira-work`). `build_smoke.py` checks the gate (no invocation while unconfigured), the CONFIGURED report, the loop and the comment. Live-checked on a demo site: NEVER_CONFIGURED → CONFIGURED → NOT_CONFIGURED all behaved as documented.
- Base agent: `main.py` registers extra routes when `app/config_api.py` exists; `installations.unconfigure()`.
- From the second independent run: `site_smoke.py` waits up to 10 minutes for a new agent to become searchable (assignable search lags installs by ~8 minutes), retries network errors, records each result as soon as it has it, and remembers the install cloudId; `dev_tunnel.py` records `site.reachable`; agent restarts append to `agent.log`; `detect_env.py` names the stale Forge CLI it found; uninstall/reinstall (`site.reinstall`) and a cleanup recipe are in testing.md.

- From the third independent run (phases 0–8, 34 pass): the phase 8 redeploy needs `--approve MAJOR_VERSION_RULE` (new scope), now in build.md and printed by `build_stage.py`; model calls retry timeouts and 429/5xx (`LLM_RETRIES`, 45 s read timeout; the config-page test makes one 15 s attempt); `state.py` accepts phase `build` and keeps up to 5 earlier results per test in `history`; `dev_tunnel.py --stop` stops only this project's tunnel (pidfile); config page says "Disconnected" after a disconnect; notes on hanging `forge uninstall` and on where streamed steps are visible.

Existing 0.2.0 projects: nothing changes until you run phase 8.

## 0.2.0 (2026-12-23)

From a live run on a Forge demo site (Python agent, Forge CLI 16.2.0, Node 24): install event, assignment, @mention and chat all answered in Jira with verified tokens.

- **Test target is now a Forge demo site** (`forge site provision`, install `--demo-site`), asked as `answers.demo_site`. `test_site` / `test_site_kind` are gone. Reason: Rovo never activates on orgs whose admin uses a generic email domain, and free Cloud developer sites have no Rovo. Company sites move to phase 6.
- `detect_env.py`: exact Node range for Forge CLI 16 (22.21 is rejected), checks the CLI really runs, accepts `FORGE_EMAIL`/`FORGE_API_TOKEN`, checks the Developer Space, the agent port, tunnel egress (7844 / ngrok edge) and the demo site.
- `contract_test.py` detects the agent's auth mode itself (it used to trust `answers.auth_mode` and checked only the 401 against an unauthenticated agent).
- `dev_tunnel.py` proves the URL from outside (401 without a token), copes with local DNS lag, and has `--verify <url>` for hosted agents.
- New `site_smoke.py`: scripted assignment and @mention on the demo site, checked against the agent log.
- New `references/reachability.md`: tunnels vs hosting behind corporate firewalls. `dev_tunnel` answer `own` is now `hosted`.
- Register is non-interactive (`developer-spaces create`, `register -s <id> -y`); deploy carries `--approve SYSTEM_USER_CHANGE_RULE`; `npm install` before validate; agent READMEs log to `agent.log` and no longer copy `.env.example` over the scaffolded `.env`.

- After an independent end-to-end run by a fresh agent (12 minutes, empty folder to replies in Agent sessions and Rovo Chat, input request and cancel included): `dev_tunnel.py` can no longer pass without seeing the 401 (it connects through public DNS with the right SNI when local DNS lags); `site_smoke.py` also checks the install landed on `answers.demo_site` and tests the input request; undo commands go through `with-env.sh`; cancel test recipe (`DEMO_DELAY_SECONDS=45`, Stop generating); Node-on-PATH recipe for coding agents; standard test names; the agent listens on loopback only with `AUTH_MODE=none`.

Existing projects: set `answers.demo_site`, re-run phase 2, and re-run phase 5 against the demo site.

## 0.1.0 (2026-12-02)

First version: questions, environment check, resumable state, Forge app plus a Python or TypeScript agent with Forge Invocation Token verification, contract test, tunnel helper, and a staged test plan that tests on the developer's own site with the `production` Forge environment, then optionally shares by private link.

Checked in a live run on a production Jira site (Python agent, Forge CLI 16.0.0): install event, assignment, input request, @mention, and a Jira read with the invoking user's token. Not yet checked live: the TypeScript agent, chat, cancel, a non-contributor user, and sharing by link.
