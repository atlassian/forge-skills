# {{AGENT_NAME}}: test record

Fill in the Result column as you go. A step passes only when you saw the expected result yourself.

## 1. Local (no Atlassian involved)

| # | Test | How | Expected | Result |
|---|---|---|---|---|
| L1 | Unit tests | `agent/`: run the test command in `agent/README.md` | all pass | |
| L2 | Contract test (agent on `AUTH_MODE=none`) | `contract_test.py --project . --url http://localhost:{{AGENT_PORT}}` | all checks pass | |
| L3 | Auth rejects strangers (agent on `AUTH_MODE=fit`) | same command | `auth.rejects_unauthenticated` passes | |
| L4 | Manifest valid | `forge-app/`: `npm install && npm run validate` | `manifest.yml is valid` | |

## 2. Test site (`forge deploy -e production`, `forge_run.py install`, `AUTH_MODE=fit`)

Site: `__________.atlassian.net` (Rovo on; demo / other) · Agent URL: `https://__________` · Exposed by: tunnel / hosted

| # | Test | How | Expected | Result |
|---|---|---|---|---|
| S1 | Reachable from outside | `dev_tunnel.py` or `dev_tunnel.py --verify <url>` | output starts `HTTP 401 without a token` (agent log shows a matching 401) | |
| S2 | Install event reaches the agent | `forge_run.py --project . install` | agent log: `lifecycle avi:forge:installed:app cloudId=...` after a verified token with environment PRODUCTION | |
| S3 | Agent shows up | Assignee picker on a work item, and the Rovo chat agent selector | **{{AGENT_NAME}}** listed | |
| S4 | Assignment | `site_smoke.py` (or assign by hand) | PASS `site.assign`; the work item's Agent sessions panel shows the reply with the work item status | |
| S5 | @mention | `site_smoke.py` (or `@{{AGENT_NAME}}` in a comment) | PASS `site.mention`; a reply in Agent sessions | |
| S6 | Chat | Ask Rovo → Change agent → **{{AGENT_NAME}}** → send a message | reply in the chat panel; log `invocationType=chat` | |
| S7 | Ask for input | `site_smoke.py` creates it (`site.input_request`); press **Continue** on its Agent sessions card and answer | the same task completes (log `new_task=False`) | |
| S8 | Cancel | agent restarted with `DEMO_DELAY_SECONDS=45`; chat, then **Stop generating** | log `CancelTask`, `TASK_STATE_CANCELED` | |
| S9 | User permissions | The reply's status line | read with your permissions, not "not read" | |
| S10 | A non-contributor can use it (optional) | A colleague invited to the site assigns a work item | reply arrives | |
| S11 | Uninstall and reinstall | `forge_run.py --project . reinstall` | new `installationId` in the agent log | |

## 3. Company or partner site (optional, private link, hosted agent)

| # | Test | How | Expected | Result |
|---|---|---|---|---|
| X1 | Link install | their site admin installs from the Distribution link | install event from their cloudId | |
| X2 | Repeat S4 to S8 on their site | | same as above | |

## 4. Build stage (optional, phase 8)

| # | Test | How | Expected | Result |
|---|---|---|---|---|
| B1 | Unit tests after the build stage | `agent/`: pytest | 19 pass | |
| B2 | Inactive until configured | fresh install, `build_smoke.py --expect-unconfigured` | PASS `build.gate`: assignment succeeds, no call reaches the agent in 90 s | |
| B3 | Jira says it is not configured | Rovo Chat → the agent | "isn't ready to chat because it hasn't been configured" + "Go to agent settings" | |
| B4 | Configure | admin page: base URL, model, key → Save and activate | "Saved. The agent is active."; log `configuration-state CONFIGURED -> HTTP 204` | |
| B5 | Real loop | `build_smoke.py` | PASS `build.loop` (model + tool calls, ≥3 streamed updates, COMPLETED) | |
| B6 | Completion comment | `build_smoke.py` | PASS `build.comment`: comment by the agent (app account), Markdown rendered | |
| B7 | Seen in Jira | open the work item | Agent sessions shows the answer; comment author is the agent | |
| B8 | Disconnect | admin page → Disconnect; `build_smoke.py --expect-unconfigured` | `NOT_CONFIGURED -> HTTP 204`; PASS `build.gate` again | |

## Skill feedback

Anything the skill got wrong or did not cover (commands that changed, unexpected errors):

-
