"""The agent's logic (build stage): a small LLM tool loop that works on a Jira work item.

`handle` runs in the background for one task:
  1. pick the site's model from the configuration page (no model = not configured)
  2. loop: ask the model; run the tools it calls (read work item / search, as the invoking user);
     stream every step to Jira with `emit.working`
  3. finish with the model's answer (`emit.completed`) and, for assignments and @mentions, post a short
     "done" comment on the work item as the agent (app system token)

Keep the Emitter contract: report progress with `emit.working`, end with `emit.completed` / `emit.failed`,
or pause with `emit.input_required` / `emit.auth_required`. Text may use Markdown.
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass

from . import config_api, jira_tools, llm
from .auth import Invocation
from .config import Settings

log = logging.getLogger("agent.logic")

MAX_STEPS = int(os.environ.get("AGENT_MAX_STEPS", "6"))
COMMENT_ON = {"ISSUE_ASSIGNMENT", "ISSUE_COMMENT_MENTION"}

TOOLS = [
    {"type": "function", "function": {
        "name": "get_work_item",
        "description": "Read a Jira work item: summary, description, status, type, priority, labels and the latest comments.",
        "parameters": {"type": "object", "properties": {"key": {"type": "string", "description": "Work item key, e.g. ABC-123"}},
                       "required": ["key"]}}},
    {"type": "function", "function": {
        "name": "search_work_items",
        "description": "Search Jira with JQL, for related or duplicate work. Returns key, summary and status.",
        "parameters": {"type": "object", "properties": {
            "jql": {"type": "string", "description": "JQL, e.g. project = ABC AND text ~ \"login\" ORDER BY updated DESC"},
            "limit": {"type": "integer", "description": "1 to 10, default 5"}}, "required": ["jql"]}}},
]


@dataclass
class Turn:
    texts: list[str]
    data: dict
    invocation: Invocation
    settings: Settings

    @property
    def latest_text(self) -> str:
        return self.texts[-1] if self.texts else ""


class Emitter:
    def __init__(self, set_state):
        self._set_state = set_state

    async def working(self, text: str) -> None:
        self._set_state("TASK_STATE_WORKING", text)

    async def input_required(self, text: str) -> None:
        self._set_state("TASK_STATE_INPUT_REQUIRED", text)

    async def auth_required(self, text: str) -> None:
        self._set_state("TASK_STATE_AUTH_REQUIRED", text)

    async def completed(self, text: str) -> None:
        self._set_state("TASK_STATE_COMPLETED", text)

    async def failed(self, text: str) -> None:
        self._set_state("TASK_STATE_FAILED", text)


def system_prompt(settings: Settings) -> str:
    return (
        f"You are {settings.agent_name}, an AI teammate working inside Jira for the person who invoked you. "
        "Use the tools to read the work item (and search related work when useful) before you answer; never invent "
        "facts about the work item. Then do what was asked. If nothing specific was asked, propose a concrete plan: "
        "a one-line summary, the likely cause or approach, 3 to 5 next steps, and open questions. "
        "Answer in Markdown, under 300 words. Start with a one-line summary."
    )


def first_message(turn: Turn) -> str:
    data = turn.data
    issue = data.get("issue") or {}
    fields = issue.get("fields") or {}
    parts = ["Jira sent you this request:", *turn.texts]
    if fields.get("key"):
        parts.append(f"Work item: {fields.get('key')} ({fields.get('summary', '')}).")
    if data.get("comment"):
        parts.append(f"Triggering comment: {data['comment'].get('body', '')}")
    if data.get("invocationType"):
        parts.append(f"Invocation type: {data['invocationType']}.")
    return "\n\n".join(p for p in parts if p)


async def run_tool(turn: Turn, name: str, args: dict, emit: Emitter) -> str:
    inv = turn.invocation
    try:
        if name == "get_work_item":
            await emit.working(f"Reading {args.get('key')}…")
            return json.dumps(await jira_tools.get_work_item(inv, str(args.get("key", ""))))
        if name == "search_work_items":
            await emit.working(f"Searching Jira: `{args.get('jql', '')[:120]}`")
            return json.dumps(await jira_tools.search_work_items(inv, str(args.get("jql", "")), int(args.get("limit") or 5)))
    except jira_tools.JiraError as exc:
        return json.dumps({"error": str(exc)})
    except (TypeError, ValueError) as exc:
        return json.dumps({"error": f"bad arguments: {exc}"})
    return json.dumps({"error": f"unknown tool {name}"})


async def handle(turn: Turn, emit: Emitter) -> None:
    data = turn.data
    fields = (data.get("issue") or {}).get("fields") or {}
    key = fields.get("key")
    invocation_type = data.get("invocationType", "chat")

    cfg = config_api.llm_config_for(turn.settings, turn.invocation.cloud_id)
    if cfg is None:
        await emit.auth_required(f"{turn.settings.agent_name} isn't configured for this site. "
                                 "Ask a Jira admin to open Apps → Manage apps → the agent → Configure.")
        return

    if invocation_type == "ISSUE_ASSIGNMENT" and key and not (fields.get("description") or "").strip() and len(turn.texts) == 1:
        await emit.input_required(f"{key} has no description. What would you like me to do with it?")
        return

    await emit.working(f"Working on {key}…" if key else "Working on it…")
    messages = [{"role": "system", "content": system_prompt(turn.settings)},
                {"role": "user", "content": first_message(turn)}]
    answer = ""
    for step in range(1, MAX_STEPS + 1):
        await emit.working(f"Thinking (step {step})…")
        try:
            msg = await llm.chat(cfg, messages, TOOLS)
        except llm.LlmError as exc:
            log.warning("task failed on the model call: %s", exc)
            await emit.failed(f"The model call failed: {exc}")
            return
        calls = msg.get("tool_calls") or []
        messages.append({k: v for k, v in msg.items() if k in ("role", "content", "tool_calls")} | {"role": "assistant"})
        if msg.get("content") and calls:
            await emit.working(msg["content"].strip()[:500])
        if not calls:
            answer = (msg.get("content") or "").strip()
            break
        for call in calls:
            fn = call.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            log.info("tool %s %s", fn.get("name"), {k: str(v)[:80] for k, v in args.items()})
            result = await run_tool(turn, fn.get("name", ""), args, emit)
            messages.append({"role": "tool", "tool_call_id": call.get("id"), "content": result[:6000]})
    if not answer:
        answer = "I ran out of steps before finishing. Try asking for something narrower."

    if key and invocation_type in COMMENT_ON:
        await emit.working(f"Posting a summary comment on {key}…")
        try:
            await jira_tools.add_comment_as_agent(turn.invocation, key, f"{turn.settings.agent_name} finished this task.\n\n{answer[:3000]}")
            answer += f"\n\n_Posted a summary comment on {key}._"
        except jira_tools.JiraError as exc:
            log.warning("completion comment failed: %s", exc)
            answer += f"\n\n_Could not post the summary comment on {key}: {exc}_"
    await emit.completed(answer)
