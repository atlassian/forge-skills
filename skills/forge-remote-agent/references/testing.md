# Test plan

Stages, each proving more of the real path. `PROJECT_DIR/TESTING.md` is the checklist the developer fills in; record results in state with `state.py test <name> pass|fail "<note>"` (the scripts record their own).

## Stage 1: local (phase 4)

`P=PROJECT_DIR`, scripts in `SKILL_DIR/scripts/`.

1. `agent_ctl.py --project P setup` then `agent_ctl.py --project P test` (records `unit`). The tests cover every method, context rules, cancel, error codes, streaming, token checks, per-installation isolation and lifecycle events.
2. `agent_ctl.py --project P start --auth none`, then `contract_test.py --project P --url http://localhost:<port>`: the full contract in [a2a-contract](a2a-contract.md) (assignment, polling, input request, contexts, cancel, errors, streaming). With `AUTH_MODE=none` the agent listens on 127.0.0.1 only.
3. `agent_ctl.py --project P restart --auth fit`, contract test again: only `auth.rejects_unauthenticated`, which must pass. Leave the agent running on `fit`.
4. `npm install && npm run validate` in `forge-app/` (done in phase 3; record `manifest_validate` if not yet).

## Stage 2: the test site (phase 5)

Target `answers.site`, Forge **production** environment, agent on `fit`. On a site with real users, confirm with the developer before step 2.

1. **Reachable over HTTPS** ([reachability](reachability.md)). Tunnel: `dev_tunnel.py --project P` in the background (port from state); hosted: `dev_tunnel.py --project P --verify https://<host>`. Both pass only when a tokenless call from outside gets 401 (records `site.reachable`).
2. **Deploy**: `forge_run.py --project P deploy`. Exit code 3 = an approval is needed: relay the printed explanation, then re-run with the printed `--approve`.
3. **Install**: `forge_run.py --project P install`. It waits for the install event (30 s to 3 min) and records `site.install_event`.
4. **Scripted checks**: `site_smoke.py --project P`. Confirms the install landed on `answers.site` (cloudId), waits up to 10 minutes for the agent to appear in assignable-user search (new installs lag ~8 minutes), then assignment, @mention and an empty work item that must ask for input; each checked in the agent log. Records `site.install_target`, `site.assign`, `site.mention`, `site.input_request` and prints the work item URLs.
5. **Look in Jira**: the first work item's **Agent sessions** panel shows the reply ("… got your request … Status read with your permissions"). Record `site.reply_in_jira`. The log proves the agent answered; only Jira proves the user sees it.
6. **Jira UI** (the developer, or a browser tool logged in to the site; the first visit may show onboarding dialogs: click through them):
   - **Chat**: Ask Rovo → "Change agent" → click "Search agents", type the name → pick it → send a message → reply in the panel; log `invocationType=chat`. Record `site.chat`.
   - **Answer the input request**: the empty work item's Agent sessions card shows **Continue** (a second click may be needed) → answer in the Rovo panel → the same task completes (log `new_task=False`). Record `site.input_answered`.
   - **Cancel**: `agent_ctl.py --project P restart --auth fit --env DEMO_DELAY_SECONDS=45` (same port, tunnel stays valid), send a chat message, press **Stop generating** → log `CancelTask`, `TASK_STATE_CANCELED` (Jira shows no marker). Then `agent_ctl.py --project P restart --auth fit`. Record `site.cancel`.
7. **Reinstall**: `forge_run.py --project P reinstall` → a new installation id (records `site.reinstall`).
8. Optional: a colleague who is not an app contributor, invited to the site, assigns a work item once.
9. Platform-side problems: `forge_run.py --project P raw -- logs -e production`.

**Cleanup** at the end of a session: `cleanup.py --project P` (uninstalls this app, stops this project's agent and tunnel; touches nothing else; work items stay on the site).

## Stage 3: a company site (phase 6, optional)

See [private-distribution](private-distribution.md).

## Test names

Record with `state.py test <name> pass|fail "<note>"`; the scripts record theirs. `state.py get tests` lists them all (`show` prints only counts).

| Phase | Names |
|---|---|
| 3 | `manifest_validate`, `forge_lint` (pass = no finding other than the expected approval) |
| 4 | `unit`, `contract.*` (by the script) |
| 5 | `site.reachable` (by `dev_tunnel.py`), `site.install_event`, `site.install_target`, `site.assign`, `site.mention`, `site.input_request` (by `site_smoke.py`), `site.reply_in_jira`, `site.chat`, `site.input_answered`, `site.cancel`, `site.reinstall` |

## What "pass" means

A phase passes only on evidence the developer saw: a reply rendered in Jira plus the matching verified-token line in the agent log. "Deployed" and "installed" are steps, not results.
