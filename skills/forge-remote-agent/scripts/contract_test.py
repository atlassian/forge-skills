#!/usr/bin/env python3
"""Play Jira against a running agent and check the A2A 1.0 behaviour Jira relies on.

  contract_test.py --url http://localhost:8080 [--project DIR] [--no-stream] [--auth-mode fit|none|auto]

Standard library only. With --project it reads `streaming` from the state file and records results.
Auth mode defaults to `auto`: it probes the running agent with an unauthenticated call (401 means the
agent runs with AUTH_MODE=fit), so the result always matches how the agent was started.
With auth on it only checks that unauthenticated calls are rejected (it cannot mint a real Forge
token); the authenticated path is covered by the agent's unit tests and by the site test.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

STATE = Path(__file__).resolve().parent / "state.py"
TERMINAL = {"TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED", "TASK_STATE_REJECTED"}
INTERRUPTED = {"TASK_STATE_INPUT_REQUIRED", "TASK_STATE_AUTH_REQUIRED"}


class Check(Exception):
    pass


def post(url: str, body: dict, timeout: float = 30) -> tuple[int, dict | None]:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, None


def post_sse(url: str, body: dict, timeout: float = 60) -> list[dict]:
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Accept": "text/event-stream"})
    events = []
    with urllib.request.urlopen(req, timeout=timeout) as r:
        ctype = r.headers.get("Content-Type", "")
        if not ctype.startswith("text/event-stream"):
            raise Check(f"streaming reply has Content-Type {ctype!r}, expected text/event-stream")
        for raw in r:
            line = raw.decode().rstrip("\n")
            if line.startswith("data:"):
                events.append(json.loads(line[5:].strip()))
    return events


def rpc(method: str, params: dict) -> dict:
    return {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": method, "params": params}


def assignment(description: str) -> dict:
    return {"message": {"role": "ROLE_USER", "messageId": str(uuid.uuid4()), "parts": [
        {"text": "You have been assigned to a work item \"Contract test\". Analyze the details of the work item and get started."},
        {"data": {"userAccountId": "contract-user", "agentAccountId": "UNKNOWN", "invocationType": "ISSUE_ASSIGNMENT",
                  "issue": {"id": "10001", "fields": {"key": "CT-1", "summary": "Contract test", "description": description}}}},
    ]}}


def chat(text: str, context_id: str | None = None) -> dict:
    msg = {"role": "ROLE_USER", "messageId": str(uuid.uuid4()), "parts": [{"text": text}]}
    if context_id:
        msg["contextId"] = context_id
    return {"message": msg}


def result_of(status: int, body: dict | None, what: str) -> dict:
    if status != 200 or body is None:
        raise Check(f"{what}: HTTP {status}")
    if "error" in body:
        raise Check(f"{what}: JSON-RPC error {body['error']}")
    return body["result"]


def check_task(task: dict, what: str) -> None:
    for k in ("id", "contextId", "status"):
        if k not in task:
            raise Check(f"{what}: task has no {k!r}")
    state = task["status"].get("state", "")
    if not state.startswith("TASK_STATE_"):
        raise Check(f"{what}: state {state!r} is not an A2A 1.0 TASK_STATE_* value")
    msg = task["status"].get("message")
    if msg is not None:
        if msg.get("role") != "ROLE_AGENT" or not msg.get("messageId") or not msg.get("parts"):
            raise Check(f"{what}: status.message needs role ROLE_AGENT, messageId and parts")


def poll(url: str, task_id: str, until: set[str], timeout: float) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        task = result_of(*post(url, rpc("GetTask", {"id": task_id})), "GetTask")
        check_task(task, "GetTask")
        if task["status"]["state"] in until:
            return task
        if task["status"]["state"] in TERMINAL:
            raise Check(f"task ended as {task['status']['state']}, expected one of {sorted(until)}")
        time.sleep(1)
    raise Check(f"task did not reach {sorted(until)} within {timeout}s")


def run_checks(base: str, stream: bool, auth_mode: str, timeout: float) -> list[tuple[str, bool, str]]:
    url = base.rstrip("/") + "/a2a/json-rpc"
    results: list[tuple[str, bool, str]] = []

    def check(name: str, fn) -> None:
        try:
            note = fn() or ""
            results.append((name, True, note))
        except (Check, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            results.append((name, False, str(e)))

    if auth_mode == "fit":
        def rejects():
            status, _ = post(url, rpc("SendMessage", chat("hello")))
            if status != 401:
                raise Check(f"unauthenticated call got HTTP {status}, expected 401")
        check("auth.rejects_unauthenticated", rejects)
        return results

    ctx: dict = {}

    def send_assignment():
        res = result_of(*post(url, rpc("SendMessage", assignment("Check the contract"))), "SendMessage")
        if "task" not in res:
            raise Check("SendMessage result must contain 'task' for work-item invocations")
        check_task(res["task"], "SendMessage")
        ctx["sent"] = True
        if res["task"]["status"]["state"] in TERMINAL:
            return "returned a terminal task directly (allowed, but long work should return WORKING and finish in the background)"
        ctx["task"] = res["task"]

    def poll_to_done():
        if not ctx.get("sent"):
            raise Check("not run: SendMessage failed")
        if "task" not in ctx:
            return "skipped (task already terminal)"
        done = poll(url, ctx["task"]["id"], {"TASK_STATE_COMPLETED"}, timeout)
        if not (done["status"].get("message") or {}).get("parts"):
            raise Check("completed task has no status.message for Jira to show")

    def input_and_follow_up():
        res = result_of(*post(url, rpc("SendMessage", assignment(""))), "SendMessage")
        task = res["task"]
        paused = poll(url, task["id"], INTERRUPTED | {"TASK_STATE_COMPLETED"}, timeout)
        if paused["status"]["state"] == "TASK_STATE_COMPLETED":
            return "agent never asks for input (fine if intended)"
        res2 = result_of(*post(url, rpc("SendMessage", chat("Please continue", task["contextId"]))), "follow-up SendMessage")
        if res2["task"]["id"] != task["id"]:
            raise Check("a follow-up to a paused task must continue the same task (one open task per context)")
        poll(url, task["id"], {"TASK_STATE_COMPLETED"}, timeout)

    def new_chat_gets_context():
        res = result_of(*post(url, rpc("SendMessage", chat("Hello from the contract test"))), "SendMessage (chat)")
        task = res.get("task") or {}
        if not task.get("contextId"):
            raise Check("a message without contextId must get a new contextId back")
        final = poll(url, task["id"], TERMINAL | INTERRUPTED, timeout)
        res2 = result_of(*post(url, rpc("SendMessage", chat("Again", task["contextId"]))), "SendMessage (same context)")
        if res2["task"]["id"] == task["id"] and final["status"]["state"] in TERMINAL:
            raise Check("a message after a terminal task must create a new task")
        if res2["task"]["contextId"] != task["contextId"]:
            raise Check("the new task must keep the same contextId")

    def cancel():
        res = result_of(*post(url, rpc("SendMessage", assignment("Long job"))), "SendMessage")
        task = res["task"]
        if task["status"]["state"] in TERMINAL:
            return "skipped (task already terminal)"
        canceled = result_of(*post(url, rpc("CancelTask", {"id": task["id"]})), "CancelTask")
        if canceled["status"]["state"] != "TASK_STATE_CANCELED":
            raise Check(f"CancelTask returned {canceled['status']['state']}")
        status, body = post(url, rpc("CancelTask", {"id": task["id"]}))
        if not body or (body.get("error") or {}).get("code") != -32002:
            raise Check("canceling a terminal task must return error -32002 (TaskNotCancelable)")

    def not_found():
        status, body = post(url, rpc("GetTask", {"id": str(uuid.uuid4())}))
        if not body or (body.get("error") or {}).get("code") != -32001:
            raise Check("GetTask for an unknown id must return error -32001 (TaskNotFound)")

    def streaming():
        events = post_sse(url, rpc("SendStreamingMessage", assignment("Stream it")))
        if not events:
            raise Check("stream had no events")
        results_ = [e.get("result") or {} for e in events]
        if "task" not in results_[0] and "message" not in results_[0]:
            raise Check("first stream event must be a task (or a message)")
        last = results_[-1].get("statusUpdate") or results_[-1].get("task") or {}
        state = (last.get("status") or {}).get("state")
        if state not in TERMINAL | INTERRUPTED:
            raise Check(f"stream closed in state {state}, expected a terminal or interrupted state")
        if "task" in results_[0] and len(results_) > 1 and "statusUpdate" not in results_[-1]:
            raise Check("end the stream with a statusUpdate event carrying the final state")
        return f"{len(events)} events, ended {state}"

    check("send_message.assignment", send_assignment)
    check("get_task.poll_to_completed", poll_to_done)
    check("input_required.follow_up_same_task", input_and_follow_up)
    check("context.new_and_reused", new_chat_gets_context)
    check("cancel_task", cancel)
    check("errors.task_not_found", not_found)
    if stream:
        check("streaming.send_streaming_message", streaming)
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="agent base URL, e.g. http://localhost:8080")
    ap.add_argument("--project", type=Path)
    ap.add_argument("--auth-mode", choices=["fit", "none", "auto"], default="auto")
    ap.add_argument("--no-stream", action="store_true")
    ap.add_argument("--timeout", type=float, default=60)
    args = ap.parse_args()

    answers = {}
    if args.project:
        out = subprocess.run([sys.executable, str(STATE), "--project", str(args.project), "get", "answers"],
                             capture_output=True, text=True).stdout.strip()
        answers = json.loads(out) if out and out != "null" else {}
    auth_mode = args.auth_mode
    if auth_mode == "auto":
        try:
            code, _ = post(args.url.rstrip("/") + "/a2a/json-rpc", rpc("GetTask", {"id": "probe-" + str(uuid.uuid4())}), timeout=10)
        except OSError as e:
            sys.exit(f"Agent not reachable at {args.url}: {e}. Start it first (agent/README.md).")
        auth_mode = "fit" if code == 401 else "none"
        print(f"auth mode detected from the running agent: {auth_mode}")
    stream = not args.no_stream and answers.get("streaming", True)

    results = run_checks(args.url, stream, auth_mode, args.timeout)
    width = max(len(n) for n, _, _ in results)
    for name, ok, note in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<{width}}  {note}")
        if args.project:
            subprocess.run([sys.executable, str(STATE), "--project", str(args.project), "test",
                            f"contract.{name}", "pass" if ok else "fail", note], capture_output=True)
    if auth_mode == "fit":
        print("\nThe agent runs with AUTH_MODE=fit, so only rejection was checked. For the full contract, restart it with AUTH_MODE=none and run this again.")
    sys.exit(0 if all(ok for _, ok, _ in results) else 1)


if __name__ == "__main__":
    main()
