---
name: forge-remote-agent
description: >-
  Builds and tests a remote A2A agent that Jira can assign work to, @mention and chat with, through a Forge
  rovo:agentConnector app, from an empty folder to a verified install on a Jira site with Rovo. Checks the
  machine, scaffolds the Forge app and a Python or TypeScript agent with invocation-token auth, then tests
  locally and in Jira with scripted checks; resumes after a failed run. Optional build stage turns the stub
  into a working agent: inactive until an admin configures it, then a real LLM loop that streams its steps to
  Jira and comments when done. Use when someone wants to build an A2A or remote agent for Jira, connect their
  agent to Atlassian or Rovo, scaffold an agentConnector app, test an agent in Jira, add a configuration step
  or a real model loop to such an agent, or resume a run of this skill.
license: Apache-2.0
compatibility: >-
  macOS or Linux; python3 3.10+; Node >= 24.22.1 (or >= 22.23.4) with Forge CLI 16+; an Atlassian API token; a
  Jira Cloud site with Rovo where you are admin (or a free Forge demo site); HTTPS reachability for the agent
  (tunnel or host).
metadata:
  labels: "jira,atlassian,forge,rovo,agent,a2a,remote"
  maintainer: francox9
  namespace: cloud
---

# Forge remote agent: from zero to a working agent in Jira

A tested path to your first remote agent in Jira: scaffold it, run it locally, install it on your Jira site, and see it answer there. Phase 8 then turns the stub into a working agent.

`SKILL_DIR` is this skill's folder; `PROJECT_DIR` the developer's project (current directory unless they choose another). Progress lives in `PROJECT_DIR/.forge-remote-agent/state.json`, written only by the scripts, so a failed run resumes where it stopped. Every script takes `--project PROJECT_DIR`; run them, do not read them. All are Python standard library: `python3 SKILL_DIR/scripts/<name>.py`.

| Script | Does |
|---|---|
| `state.py` | `init`, `show`, `get`, `set key=value`, `test name pass\|fail "note"`, `phase name` (refuses a phase whose evidence is missing; validates answers) |
| `detect_env.py` | phase 2 checks, each with its fix |
| `forge_run.py` | every Forge CLI call: picks a compatible Node, injects credentials and `AGENT_BASE_URL`; `whoami`, `lint`, `deploy` (explains approvals), `install` (waits for the install event), `uninstall`, `reinstall`, `raw -- <args>`, `install-cli` |
| `scaffold.py` | generates `forge-app/`, `agent/`, `TESTING.md`; `--sync-app-id` after register |
| `agent_ctl.py` | agent `setup`, `test`, `start --auth none\|fit`, `restart`, `stop`, `status`; log appended to `agent/agent.log` |
| `contract_test.py` | plays Jira against the local agent |
| `dev_tunnel.py` | quick tunnel, or `--verify <url>` for a hosted agent; proves a tokenless call from outside gets 401; `--stop` |
| `site_smoke.py` | scripted assignment, @mention, input request on the test site, checked against the agent log |
| `build_stage.py`, `build_smoke.py` | phase 8: apply the build stage; check the configuration gate, the loop and the comment |
| `cleanup.py` | uninstall, stop agent and tunnel, for this project only |

## Prerequisites

A **Jira Cloud site with Rovo on** where the developer is admin ("Ask Rovo" shows in Jira's top bar), and an **Atlassian API token** saved in a file the developer controls. Never accept the token in chat; if pasted anyway, use it and tell them to rotate it afterwards. No such site? `forge site provision` gives a free 90-day demo site with Rovo on. Free Cloud developer sites and organizations whose admin uses gmail.com/outlook.com never get Rovo, so the agent cannot appear there. If the site has real users, say before installing that they will see the agent and that work-item text goes to the agent host, and get a yes.

## Workflow

Copy this checklist into your reply and keep it updated:

```
- [ ] 0 resume        - [ ] 4 local-test
- [ ] 1 questions     - [ ] 5 site-test
- [ ] 2 environment   - [ ] 6 share (optional)
- [ ] 3 scaffold      - [ ] 7 handoff
                      - [ ] 8 build (optional)
```

Read only the reference for the current phase. Move on with `state.py phase <next>`; it refuses until the evidence is recorded.

| # | Phase | Do | Reference |
|---|---|---|---|
| 0 | `resume` | `state.py show`. `NO_STATE` → `state.py init`. Otherwise say in one line where it stopped and continue; re-run phase 2 if older than 7 days; if `skill_version` is older than `metadata.version`, read `references/changelog.md` and tell the developer | |
| 1 | `questions` | ask all questions **in one batch**, defaults filled in; save with `state.py set` (it validates) | `references/questions.md` |
| 2 | `environment` | `detect_env.py --write-state` until it exits 0; offer each printed fix, **ask before installing**. Tunnel `blocked` → reachability first | `references/environment.md`, `references/reachability.md` |
| 3 | `scaffold` | `scaffold.py`, then register, sync, validate, lint | `references/forge-app.md` |
| 4 | `local-test` | `agent_ctl.py setup` + `test`; contract test with the agent on `none`, then on `fit` | `references/testing.md` |
| 5 | `site-test` | tunnel or hosted URL, deploy, install, `site_smoke.py`, look in Jira, chat, input answer, cancel, reinstall | `references/testing.md` |
| 6 | `share` | company or partner site by private link, hosted agent only | `references/private-distribution.md` |
| 7 | `handoff` | fill in `TESTING.md`, show applicable next steps, then offer phase 8 in one line | `references/next-steps.md` |
| 8 | `build` | `build_stage.py`, redeploy, fresh install, gate check, configure, loop check | `references/build.md` |

Any failure: `state.py set last_error="<one line>"`, then `references/troubleshooting.md`. A platform fact not covered: `references/platform-facts.md`, then the live docs. Token handling and data rules: `references/auth.md`. The A2A methods Jira calls: `references/a2a-contract.md`.

## Rules

- **Ask first** before installing software, creating a Developer Space, register, deploy, install or uninstall, `forge site provision`, `build_stage.py`, deleting files, or touching any site other than `answers.site`. One approval may cover a named batch.
- **Secrets stay out of the chat and out of state**: tokens, API keys, `.env` values, the `Authorization` and `x-forge-oauth-*` headers. Pass them as files or environment variables; type keys into web forms from a file.
- **`AUTH_MODE=none` is for phase 4 only.** Before any deploy the agent runs with `fit`; refuse otherwise: anyone with the URL could act as Jira.
- **Deployed and installed is not working.** Phases 5, 6 and 8 pass only on a reply seen in Jira plus a verified token in the agent log.
- **A new tunnel URL means a new deploy**: `AGENT_BASE_URL` is baked in at deploy time.
- **Observed beats written.** When the platform behaves differently from a reference, trust the observation, tell the developer, and add a line to `TESTING.md` → "Skill feedback".
