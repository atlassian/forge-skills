---
name: forge-feedback
description: Send feedback to the Forge team with `forge feedback`. Use when the user asks to share a suggestion or feedback about Forge, and also on your own initiative when, during any Forge work, you hit a genuine gap in Forge itself that cost real effort, such as a missing capability, documentation or CLI output that is wrong or misleading, or a limitation that forced a workaround or blocked the task. Do not use for bugs in the user's app, user or agent mistakes, transient outages, or routine errors.
license: Apache-2.0
metadata:
  labels: "atlassian,forge,feedback,suggestion"
  namespace: cloud
---

# Forge Feedback

Send one specific piece of feedback to the Forge team. Nothing is sent without the user's approval of the exact text.

## When to use

**User-initiated:** the user asks to send feedback or a suggestion to the Forge team. Go straight to drafting.

**Agent-initiated:** while doing Forge work, you hit a gap in Forge itself that the Forge team could act on and other builders would likely hit too. For example:
- a capability Forge lacks that you needed, or that forced a non-obvious workaround
- documentation, error messages, or CLI output that were wrong or misleading and cost real effort
- a platform or CLI limitation that blocked or significantly slowed the task

Do not interrupt the work. Finish or reach a stopping point on the user's task, then raise it once at the end of your reply, using the format in step 3 below.

**Do not raise feedback for:**
- bugs or misconfiguration in the user's app, or mistakes by the user or by you
- transient failures such as network errors, outages, or rate limits
- minor friction you resolved quickly, a documented limit you found quickly and designed around, or anything you are unsure is a Forge gap rather than your own misunderstanding
- anything the user already declined, or anything already raised in this conversation

Raise at most once per conversation. If you hit several gaps, combine them into one message or choose the most significant one.

## Steps

1. Draft **one** specific message covering what Forge should change, why it matters, and the desired outcome. For agent-initiated feedback, base it only on what actually happened; do not invent details. Ask the user for missing context only for user-initiated feedback, and only if necessary.
2. Remove credentials, tokens, personal information, customer data, and other sensitive details, including app names, site URLs, and identifiers that are not needed. If that loses essential context, generalize instead of asking for secrets.
3. Show the exact message and ask for explicit approval to send it with `forge feedback`. For agent-initiated feedback, make this a short closing note, for example: "While doing this I hit a Forge gap and would like to send this feedback to the Forge team: > <message>. Send it? (yes / edit / no)". Drafting or asking is not approval. If the user edits the text, get approval for the revised version.
4. After approval, run `forge feedback --message "<feedback>"` with the approved text, shell-quoted so its contents cannot execute. If you cannot run the CLI, give the user the quoted command and do not say it was sent.
5. Report the actual result. Send each approved message at most once, and do not retry on failure. Any new submission needs fresh approval.
