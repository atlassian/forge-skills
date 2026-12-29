# Phase 7: after the POC

Show only the items that apply.

| When | Do | Where to read |
|---|---|---|
| Always | Replace the stub in `agent.py` / `agent.ts` with the real agent. Keep `SendMessage` fast and the work in the background. Python: phase 8 does this for you (configuration lifecycle + LLM loop + completion comment). | [build](build.md), [a2a-contract](a2a-contract.md) |
| Tasks run longer than a process lives, or more than one instance runs | Move the task store to durable storage (tasks are in memory now). Jira keeps polling until a terminal state. | `tasks.py` / `tasks.ts` |
| Your service has its own tenants | Tenant mapping: a `jira:adminPage` with `useAsConfig: true` that calls your remote with `invokeRemote()` and a signed `installationId`; answer `TASK_STATE_AUTH_REQUIRED` until it is done. | [auth](auth.md), remote-agents guide "Agent configuration" |
| Users need their own account in your service | Account linking via `jira:personalSettingsPage`; `AUTH_REQUIRED` with a link to it until linked. | same |
| Clean up on uninstall | `preUninstall` trigger to the remote; 55 s to finish. | remote-agents guide "Agent installation" |
| Rich UI in replies | A2UI extension in `protocols.agent2Agent.extensions` (see the reference app below). | |
| Going public | Marketplace listing: security review, privacy and data handling answers, support. | developer.atlassian.com/platform/marketplace |

Reference implementation with an agent simulator, scenarios and a streaming smoke suite: https://github.com/atlassian-labs/explore-forge-remote-agent
