"""The agent's own logic. Replace `handle` with yours; keep the Emitter contract.

`handle` runs in the background for one task. Report progress with `emit.working`, end with
`emit.completed` / `emit.failed`, or pause with `emit.input_required` / `emit.auth_required`.
Text is shown to the user in Jira and may use Markdown (including <details> blocks).
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

from . import jira
from .auth import Invocation
from .config import Settings

log = logging.getLogger("agent.logic")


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


async def handle(turn: Turn, emit: Emitter) -> None:
    data = turn.data
    issue = data.get("issue") or {}
    fields = issue.get("fields") or {}
    key = fields.get("key")
    invocation_type = data.get("invocationType", "Rovo chat")

    await emit.working(f"Looking at {key}…" if key else "Working on it…")

    if invocation_type == "ISSUE_ASSIGNMENT" and key and not (fields.get("description") or "").strip() and len(turn.texts) == 1:
        await emit.input_required(f"{key} has no description. What would you like me to do with it?")
        return

    await asyncio.sleep(turn.settings.demo_delay_seconds)

    lines = [f"**{turn.settings.agent_name}** got your request.", "", f"- Invoked by: `{invocation_type}`"]
    if key:
        lines.append(f"- Work item: {key}, {fields.get('summary', '')}")
        if turn.settings.read_work_item:
            status = await jira.read_status(turn.invocation, issue.get("id") or key)
            lines.append(f"- Status read with your permissions: {status}")
    if data.get("comment"):
        lines.append(f"- Your comment: {data['comment'].get('body', '')}")
    if data.get("automation", {}).get("prompt"):
        lines.append(f"- Automation prompt: {data['automation']['prompt']}")
    if len(turn.texts) > 1:
        lines.append(f"- Your follow-up: {turn.latest_text}")
    elif not key:
        lines.append(f"- You said: {turn.latest_text}")
    lines += ["", "Replace `app/agent.py` with your agent's logic."]
    await emit.completed("\n".join(lines))
