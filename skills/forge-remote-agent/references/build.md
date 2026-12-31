---
description: Phase 8 — turn the tested POC into a working agent: configuration lifecycle (NEVER_CONFIGURED until an admin configures it), a real LLM tool loop that streams to Jira, and a completion comment.
---

# Phase 8: build a working agent

Offer this after phase 7 when phase 5 passed. It replaces the stub with a small but real agent and adds the configuration lifecycle Jira expects from production agents. Python agent only for now.

## What it adds

| Piece | What it does | Where |
|---|---|---|
| Configuration state (Forge EAP) | `configuration.supportsLifecycleState: true` on the agent: a new install starts **NEVER_CONFIGURED**; Jira does not invoke the agent and Rovo Chat says it "isn't ready … hasn't been configured" until the app reports CONFIGURED | `manifest.yml`, `app/config_state.py` |
| Admin configuration page | `jira:adminPage` with `useAsConfig: true` (Jira links to it after install and from the "not ready" message), UI Kit form: model base URL, model, API key | `forge-app/src/frontend/index.jsx` |
| Config endpoint | `invokeRemote()` → `/atlassian/config` on the agent, signed with a FIT and carrying the app system token. Save = test the model, store per site, `PUT …/configuration-state {CONFIGURED}`. Disconnect = forget the key, report NOT_CONFIGURED | `app/config_api.py` |
| Agent loop | OpenAI-compatible chat completions with tools (`get_work_item`, `search_work_items`, both as the invoking user); every step streams to Jira as a WORKING update; final answer as COMPLETED | `app/agent.py`, `app/llm.py`, `app/jira_tools.py` |
| Completion comment | for assignments and @mentions, a "‹agent› finished this task" comment written **as the agent** (app system token), Markdown converted to ADF. Needs scope `write:jira-work` | `app/jira_tools.py` |

Needs an API key for any OpenAI-compatible endpoint (OpenAI, OpenRouter, an AI gateway, or a local server such as Ollama — the agent calls it, so `http://localhost` works while the agent runs on the same machine). Extra headers for every model call (for example OpenRouter attribution): `LLM_EXTRA_HEADERS='{"HTTP-Referer": "...", "X-OpenRouter-Title": "..."}'` in `agent/.env`.

## Steps

`P=PROJECT_DIR`, scripts in `SKILL_DIR/scripts/`. Ask first: steps 1, 4 and 5 change the app and its install (one approval can cover them).

1. **Apply**: `build_stage.py --project P` (refuses until `site.assign` passed; `--dry-run` lists the changes; backs up replaced files; safe to run twice).
2. **Unit tests**: `agent_ctl.py --project P test` → 19 pass (protocol tests now run against the real loop with an echo model), records `build.unit`.
3. **Forge app**: `npm install` in `forge-app/` (UI Kit dependencies; React peer-dependency warnings are harmless), `npm run validate`, `forge_run.py --project P lint`.
4. **Restart and deploy**: if the model provider needs extra headers, set `LLM_EXTRA_HEADERS` in `agent/.env` now (a commented example is there). Then `agent_ctl.py --project P restart --auth fit`, then `forge_run.py --project P deploy`. The new `write:jira-work` scope makes it a major version: `deploy` stops on `MAJOR_VERSION_RULE` and explains it; tell the developer (installed sites must accept the new scope), then re-run with `--approve MAJOR_VERSION_RULE`.
5. **Fresh install**: `forge_run.py --project P reinstall`. Only new installations start NEVER_CONFIGURED; an existing one keeps working with no state. It records the configuration page URL as `forge.config_url` (`https://<site>/jira/settings/apps/configure/<appId>/<envId>`).
6. **Gate check** (installed, not configured):
   - `build_smoke.py --project P --expect-unconfigured`: assigns a work item; Jira must **not** call the agent for 90 s (`build.gate`). The assignment itself succeeds and the agent stays assignable; Jira just never starts work.
   - Rovo Chat → the agent: "This agent isn't ready to chat because it hasn't been configured…" with "Go to agent settings". Record `build.gate_ui`.
7. **Configure** (site admin, or a browser tool logged in as them): open `forge.config_url`, fill in base URL, model, API key (type the key from a file, never via a command line), **Save and activate**. The page tests the model first and shows "Saved. The agent is active."; log `configuration-state CONFIGURED -> HTTP 204`. Record `build.configure_ui`.
8. **Loop check**: `build_smoke.py --project P` → `build.configured`, then a work item with a real request: verified token, model calls, tool calls, ≥3 streamed updates, COMPLETED (`build.loop`), and the agent's comment by an app account (`build.comment`). 10 to 30 s with a fast model. Model calls retry timeouts and 429/5xx (`LLM_RETRIES`, default 2); a provider that still stalls ends the task FAILED with the reason; re-running is fine (state keeps earlier attempts in `history`).
9. **In Jira**: the printed work item shows the session as Finished with the answer and the agent as the comment's author (headings and lists rendered). The step updates ("Reading …", "Searching Jira …", "Thinking (step n)") show only while a task runs, so after the fact the log is the streaming evidence. Ask the agent something in Rovo Chat. Record `build.reply_in_jira`, `build.chat`.
10. **Disconnect** (shows the full lifecycle): **Disconnect (pause the agent)** on the page → "Disconnected: the agent is paused"; log `NOT_CONFIGURED -> HTTP 204`; `build_smoke.py --project P --expect-unconfigured` passes again. Reconfigure. Record `build.disconnect`.
11. **Cleanup**: `cleanup.py --project P`.

## Make it yours

- **Behaviour**: `system_prompt()` and `first_message()` in `app/agent.py`.
- **Tools**: add an entry to `TOOLS` and a branch in `run_tool()`. Read with the user token (`inv.user_token`) so the agent never sees more than the person who asked; write as the agent with the system token only for actions the agent owns. Add the scopes your calls need, redeploy, and upgrade installs (`forge install --upgrade`).
- **Configuration**: extend the form in `index.jsx` and the record in `config_api.py`. Report `CONFIGURED_WITH_WARNINGS` when optional settings are missing, `NOT_CONFIGURED` when credentials stop working.
- **Before real customers**: move API keys from `data/tenant_config.json` to a secrets manager, tasks to a durable store, and keep any agent memory per user (the remote-agents guide requires it).

## Observed facts (2026-12-23, Forge CLI 16.2.0, a Forge demo site)

- Unconfigured: REST assignment returns 204, the agent appears in `user/assignable/search`, and no request reaches the agent; Rovo Chat shows the "isn't ready" message with "Go to agent settings".
- `PUT https://api.atlassian.com/forge/installation/v1/{installationId}/agent/module/{moduleKey}/configuration-state` with the system token from an `invokeRemote` call returns 204; `installationId` is the UUID at the end of the FIT's `app.installationId` ARI.
- UI Kit's `useForm` has no `reset()` ("p is not a function"): mount the form after the data has loaded and pass `defaultValues`.
- `invokeRemote` reserves HTTP 401 for token failures; the config endpoint answers errors as 200 with `{ok: false, message}`.
- The adminPage `title` is already shown as the page heading.
