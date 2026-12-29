"""JSON-RPC handler for the A2A 1.0 methods Jira calls.

SendMessage           new task (or new input for the open task in the context); returns at once
SendStreamingMessage  same, answered as an SSE stream: Task first, then statusUpdate events
GetTask               Jira polls this for tasks that are not terminal and not waiting for input
SubscribeToTask       Jira reconnects a dropped stream
CancelTask            the user pressed cancel
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import AsyncIterator

from . import agent
from .auth import Invocation
from .config import Settings
from .installations import Installations
from .tasks import INTERRUPTED, TERMINAL, TaskRecord, TaskStore

log = logging.getLogger("agent.a2a")

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
TASK_NOT_FOUND = -32001
TASK_NOT_CANCELABLE = -32002
UNSUPPORTED_OPERATION = -32004

STREAMING_METHODS = {"SendStreamingMessage", "SubscribeToTask"}


class RpcError(Exception):
    def __init__(self, code: int, message: str, reason: str | None = None, metadata: dict | None = None):
        super().__init__(message)
        self.code, self.message, self.reason, self.metadata = code, message, reason, metadata or {}

    def to_json(self) -> dict:
        err = {"code": self.code, "message": self.message}
        if self.reason:
            err["data"] = [{
                "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                "reason": self.reason,
                "domain": "a2a-protocol.org",
                "metadata": self.metadata,
            }]
        return err


def rpc_result(req_id, result) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def rpc_error(req_id, err: RpcError) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": err.to_json()}


def _texts_and_data(message: dict) -> tuple[list[str], dict]:
    texts, data = [], {}
    for part in message.get("parts") or []:
        if isinstance(part.get("text"), str):
            texts.append(part["text"])
        elif isinstance(part.get("data"), dict):
            data.update(part["data"])
    return texts, data


class A2AHandler:
    def __init__(self, settings: Settings, store: TaskStore, installations: Installations):
        self.settings = settings
        self.store = store
        self.installations = installations

    def owner(self, inv: Invocation) -> str | None:
        return inv.installation_id if inv.verified else None

    def _start(self, task: TaskRecord, inv: Invocation) -> None:
        if task.runner and not task.runner.done():
            task.runner.cancel()
        turn = agent.Turn(texts=[t for m in task.inputs for t in m["texts"]], data=task.data, invocation=inv, settings=self.settings)
        emit = agent.Emitter(lambda state, text: self.store.set_state(task, state, text))

        async def run() -> None:
            try:
                await agent.handle(turn, emit)
                if not task.is_terminal and task.state not in INTERRUPTED:
                    self.store.set_state(task, "TASK_STATE_COMPLETED", "Done.")
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("agent logic failed for task %s", task.id)
                self.store.set_state(task, "TASK_STATE_FAILED", "Something went wrong while working on this. Please try again.")

        task.runner = asyncio.create_task(run())

    def _accept_message(self, params: dict, inv: Invocation) -> TaskRecord:
        message = params.get("message")
        if not isinstance(message, dict) or not message.get("parts"):
            raise RpcError(INVALID_PARAMS, "params.message with parts is required")
        texts, data = _texts_and_data(message)
        owner = self.owner(inv)
        context_id = message.get("contextId")
        if context_id and not self.store.context_owner_matches(context_id, owner):
            raise RpcError(INVALID_PARAMS, "unknown contextId")

        task = self.store.open_task_in_context(context_id, owner) if context_id else None
        if task is None:
            task = self.store.create(context_id, owner)
            task.data = data
        elif data:
            task.data.update(data)
        task.inputs.append({"texts": texts, "messageId": message.get("messageId")})
        log.info("message accepted task=%s context=%s invocationType=%s new_task=%s",
                 task.id, task.context_id, data.get("invocationType", "chat"), len(task.inputs) == 1)

        if self.settings.tenant_setup_required and not self.installations.is_configured(inv.cloud_id):
            self.store.set_state(task, "TASK_STATE_AUTH_REQUIRED",
                                 f"{self.settings.agent_name} isn't set up for this site yet. Ask a Jira admin to finish its setup, then try again.")
            return task

        self.store.set_state(task, "TASK_STATE_WORKING", "Starting…")
        self._start(task, inv)
        return task

    def _task_for(self, params: dict, inv: Invocation) -> TaskRecord:
        task_id = params.get("id")
        if not isinstance(task_id, str):
            raise RpcError(INVALID_PARAMS, "params.id is required")
        task = self.store.get(task_id, self.owner(inv))
        if task is None:
            raise RpcError(TASK_NOT_FOUND, "Task not found", "TASK_NOT_FOUND", {"taskId": task_id})
        return task

    async def call(self, method: str, params: dict, inv: Invocation) -> dict:
        if method == "SendMessage":
            task = self._accept_message(params, inv)
            await asyncio.sleep(0)
            return {"task": task.snapshot()}
        if method == "GetTask":
            return self._task_for(params, inv).snapshot()
        if method == "CancelTask":
            task = self._task_for(params, inv)
            if task.is_terminal:
                raise RpcError(TASK_NOT_CANCELABLE, "Task cannot be canceled", "TASK_NOT_CANCELABLE", {"taskId": task.id})
            if task.runner and not task.runner.done():
                task.runner.cancel()
            self.store.set_state(task, "TASK_STATE_CANCELED", "Canceled at your request.")
            return task.snapshot()
        raise RpcError(METHOD_NOT_FOUND, f"Method not found: {method}")

    def open_stream(self, method: str, params: dict, inv: Invocation) -> tuple[TaskRecord, asyncio.Queue]:
        if method == "SendStreamingMessage":
            task = self._accept_message(params, inv)
        else:
            task = self._task_for(params, inv)
            if task.is_terminal:
                raise RpcError(UNSUPPORTED_OPERATION, "Task is in a terminal state", "UNSUPPORTED_OPERATION", {"taskId": task.id})
        return task, self.store.subscribe(task)

    async def stream(self, req_id, task: TaskRecord, queue: asyncio.Queue) -> AsyncIterator[str]:
        try:
            yield _sse(rpc_result(req_id, {"task": task.snapshot()}))
            if task.is_terminal or task.state in INTERRUPTED:
                return
            while True:
                event = await queue.get()
                yield _sse(rpc_result(req_id, {"statusUpdate": event}))
                state = event["status"]["state"]
                if state in TERMINAL or state in INTERRUPTED:
                    return
        finally:
            self.store.unsubscribe(task, queue)


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"
