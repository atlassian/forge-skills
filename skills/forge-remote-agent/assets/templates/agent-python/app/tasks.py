"""In-memory A2A task store (A2A 1.0 JSON shapes).

Good enough for a POC: tasks are lost on restart. A production agent needs a durable store,
because Jira keeps polling GetTask for a task until it reaches a terminal state.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import uuid
from dataclasses import dataclass, field

log = logging.getLogger("agent.tasks")

TERMINAL = {"TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED", "TASK_STATE_REJECTED"}
INTERRUPTED = {"TASK_STATE_INPUT_REQUIRED", "TASK_STATE_AUTH_REQUIRED"}
ACTIVE = {"TASK_STATE_SUBMITTED", "TASK_STATE_WORKING", "TASK_STATE_UNSPECIFIED"}


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def new_id() -> str:
    return str(uuid.uuid4())


@dataclass
class TaskRecord:
    id: str
    context_id: str
    owner: str | None
    state: str = "TASK_STATE_SUBMITTED"
    message: dict | None = None
    timestamp: str = field(default_factory=now)
    inputs: list[dict] = field(default_factory=list)
    data: dict = field(default_factory=dict)
    subscribers: set = field(default_factory=set)
    runner: asyncio.Task | None = None

    def agent_message(self, text: str) -> dict:
        return {
            "messageId": new_id(),
            "role": "ROLE_AGENT",
            "parts": [{"text": text}],
            "taskId": self.id,
            "contextId": self.context_id,
        }

    def snapshot(self) -> dict:
        status = {"state": self.state, "timestamp": self.timestamp}
        if self.message:
            status["message"] = self.message
        return {"id": self.id, "contextId": self.context_id, "status": status}

    @property
    def is_terminal(self) -> bool:
        return self.state in TERMINAL

    @property
    def is_open(self) -> bool:
        return self.state in ACTIVE or self.state in INTERRUPTED


class TaskStore:
    def __init__(self) -> None:
        self.tasks: dict[str, TaskRecord] = {}
        self.by_context: dict[str, list[str]] = {}

    def get(self, task_id: str, owner: str | None) -> TaskRecord | None:
        task = self.tasks.get(task_id)
        if task is None or task.owner != owner:
            return None
        return task

    def open_task_in_context(self, context_id: str, owner: str | None) -> TaskRecord | None:
        for task_id in reversed(self.by_context.get(context_id, [])):
            task = self.tasks[task_id]
            if task.owner == owner and task.is_open:
                return task
        return None

    def context_owner_matches(self, context_id: str, owner: str | None) -> bool:
        ids = self.by_context.get(context_id)
        return not ids or all(self.tasks[i].owner == owner for i in ids)

    def create(self, context_id: str | None, owner: str | None) -> TaskRecord:
        task = TaskRecord(id=new_id(), context_id=context_id or new_id(), owner=owner)
        self.tasks[task.id] = task
        self.by_context.setdefault(task.context_id, []).append(task.id)
        return task

    def subscribe(self, task: TaskRecord) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        task.subscribers.add(q)
        return q

    def unsubscribe(self, task: TaskRecord, q: asyncio.Queue) -> None:
        task.subscribers.discard(q)

    def set_state(self, task: TaskRecord, state: str, text: str | None) -> None:
        if task.is_terminal:
            return
        task.state = state
        task.timestamp = now()
        task.message = task.agent_message(text) if text else None
        log.info("task %s -> %s: %s", task.id, state, (text or "").splitlines()[0][:80] if text else "")
        event = {"taskId": task.id, "contextId": task.context_id, "status": task.snapshot()["status"]}
        for q in list(task.subscribers):
            q.put_nowait(event)
