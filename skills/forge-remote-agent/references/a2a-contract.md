# The A2A contract Jira relies on

Source: developer.atlassian.com "Forge remote agents in Jira" (updated 2026-11-27) and the A2A 1.0 spec. Jira uses a subset of A2A 1.0; only the fields below matter.

## Methods (JSON-RPC 2.0, POST to `/a2a/json-rpc`)

| Method | When Jira calls it | Agent must |
|---|---|---|
| `SendMessage` | assignment, comment @mention, workflow transition, manual trigger, automation, Rovo chat, follow-up replies | Return `{"task": ...}` at once, usually `TASK_STATE_WORKING` with a short status message. Do the work in the background. |
| `GetTask` | polling, for tasks that are active or waiting on auth (not while `INPUT_REQUIRED`) | Return the task with its current state and a status message to show. |
| `SendStreamingMessage` | instead of `SendMessage` when the manifest says `streaming: true` | SSE: first event `{"task": ...}`, then `{"statusUpdate": ...}` events; close the stream on a terminal or interrupted state. `GetTask` is still required. |
| `SubscribeToTask` | a dropped stream is reconnected | Stream the current task first, then updates. Terminal task: error `-32004`. |
| `CancelTask` | the user presses cancel | Return the task as `TASK_STATE_CANCELED`; already terminal: error `-32002`. |

Unknown task id: error `-32001`. Errors carry a `google.rpc.ErrorInfo` in `error.data` (`reason`, `domain: a2a-protocol.org`).

## What arrives

`params.message.parts`: one text part (instructions, possibly with "Space Instructions" before and "Relevant Context for This Task" links after) and, for event-triggered invocations, one data part:

| Field | When |
|---|---|
| `userAccountId`, `agentAccountId`, `invocationType` | all event-triggered invocations (`ISSUE_ASSIGNMENT`, `ISSUE_COMMENT_MENTION`, `ISSUE_WORKFLOW_ASSIGNMENT`, `ISSUE_MANUAL_TRIGGER`, `AUTOMATION`) |
| `issue.id`, `issue.fields.key/summary/description` | work-item invocations (description is plain text, converted from ADF) |
| `comment.id`, `comment.body` | @mentions |
| `automation.prompt` | automation with a prompt |

Rovo chat messages have only a text part. Linked resources are titles and URLs: fetch them with the user's token if needed.

## Task and context rules

- No `contextId` on the message (new assignment, new @mention, new chat): create a new context and a new task.
- `contextId` present and that context has an open task (active or interrupted): add the message to that task.
- `contextId` present and the last task is terminal (completed, failed, canceled, rejected): create a new task in the same context. Never reuse a terminal task.
- One open task per context; return exactly one task per message.
- States: `SUBMITTED`, `WORKING` (active); `INPUT_REQUIRED`, `AUTH_REQUIRED` (interrupted); `COMPLETED`, `FAILED`, `CANCELED`, `REJECTED` (terminal). Avoid `UNSPECIFIED`. All prefixed `TASK_STATE_`.
- The user sees `status.message`. The final answer goes in the `COMPLETED` status message. Markdown works, including `<details><summary>…</summary>…</details>` (not `<details open>`).

## Shapes (A2A 1.0 JSON)

```json
{"id":"…","contextId":"…","status":{"state":"TASK_STATE_WORKING","timestamp":"2026-12-02T00:00:00Z",
  "message":{"messageId":"…","role":"ROLE_AGENT","parts":[{"text":"Looking at AW-1…"}],"taskId":"…","contextId":"…"}}}
```

Stream event: `data: {"jsonrpc":"2.0","id":"<request id>","result":{"statusUpdate":{"taskId":"…","contextId":"…","status":{…}}}}`. A2A 1.0 has no `final` flag and no `kind` field; do not send 0.3 shapes (`"kind":"task"`, `"state":"completed"`).

## Known behaviour worth knowing

- Observed on a production site (2026-12-02): with `streaming: true`, assignments and @mentions arrive as `SendStreamingMessage`; after a stream ends in `INPUT_REQUIRED`, Jira calls `GetTask` once.
- On a polled task, keep the initial `WORKING` task before reporting a pause; removing it has produced a generic Jira error (atlassian-labs/explore-forge-remote-agent, "Jira remote-agent A2A compatibility").
- On a stream, end with a `statusUpdate` that carries the terminal state rather than relying on a final full task snapshot.
