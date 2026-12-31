#!/usr/bin/env python3
"""Check the build stage on the test site: configuration gate, then the real agent loop.

  build_smoke.py --project DIR --agent-log agent/agent.log --expect-unconfigured   # right after a fresh install
  build_smoke.py --project DIR --agent-log agent/agent.log                         # after an admin saved the config page

--expect-unconfigured: assigns a work item to the agent and checks Jira does NOT call it within 90 s
  (NEVER_CONFIGURED keeps the agent inactive; the assignment itself still succeeds). Records build.gate.
Default: checks the log shows `configuration-state CONFIGURED -> HTTP 2xx` (build.configured); creates a work item
  with a real request, assigns it, and waits for the loop: verified token, at least one model call, at least one
  tool call, several streamed WORKING updates, COMPLETED (build.loop); then reads the work item's comments and
  checks the agent's "finished this task" comment is there, written by an app account (build.comment).
Credentials: FORGE_EMAIL / FORGE_API_TOKEN, as the developer. Standard library only.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from site_smoke import Jira, credentials, record, state  # noqa: E402

REQUEST = ("Since the last release, users on mobile Safari and Chrome are logged out after about 5 minutes of "
           "inactivity. Desktop is fine. Please investigate and propose next steps.")


def find_agent(jira: Jira, key: str, name: str) -> dict | None:
    for start_at in range(0, 1000, 100):
        code, users = jira.call("GET", f"/rest/api/3/user/assignable/search?project={key}&startAt={start_at}&maxResults=100")
        page = users if isinstance(users, list) else []
        hit = next((u for u in page if u.get("displayName") == name and u.get("accountType") == "app"), None)
        if hit or len(page) < 100:
            return hit
    return None


def new_item(jira: Jira, key: str, summary: str) -> str:
    code, issue = jira.call("POST", "/rest/api/3/issue", {"fields": {
        "project": {"key": key}, "issuetype": {"name": "Task"}, "summary": summary,
        "description": {"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [{"type": "text", "text": REQUEST}]}]}}})
    if code != 201:
        sys.exit(f"cannot create a work item in {key}: HTTP {code} {issue}")
    return issue["key"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--agent-log", type=Path, help="default: PROJECT/agent/agent.log")
    ap.add_argument("--project-key")
    ap.add_argument("--expect-unconfigured", action="store_true")
    ap.add_argument("--timeout", type=float, default=180)
    args = ap.parse_args()
    project = args.project.resolve()
    args.agent_log = args.agent_log or project / "agent" / "agent.log"
    email, token = credentials(project)
    if not email or not token:
        sys.exit("No Atlassian credentials: state.py set credentials.email=... credentials.token_file=...")
    site = state(project, "get", "answers.site").strip('"')
    name = state(project, "get", "answers.agent_name").strip('"')
    jira = Jira(site, email, token)

    key = args.project_key
    if not key:
        code, data = jira.call("GET", "/rest/api/3/project/search?maxResults=100")
        pick = [p for p in (data or {}).get("values", []) if p.get("projectTypeKey") in ("software", "business")]
        if not pick:
            sys.exit(f"no software/business project on {site}")
        key = pick[0]["key"]
    agent = find_agent(jira, key, name)
    if not agent:
        sys.exit(f"'{name}' is not in the assignable list of {key} yet (new installs can take minutes); run again shortly")

    log = args.agent_log
    if args.expect_unconfigured:
        start = len(log.read_text(errors="replace").splitlines())
        ikey = new_item(jira, key, f"{name} configuration gate test")
        code, _ = jira.call("PUT", f"/rest/api/3/issue/{ikey}/assignee", {"accountId": agent["accountId"]})
        print(f"assigned {ikey} (HTTP {code}); waiting 90 s to make sure Jira does not call the agent…", flush=True)
        time.sleep(90)
        calls = [l for l in log.read_text(errors="replace").splitlines()[start:] if "message accepted" in l]
        ok = code == 204 and not calls
        note = (f"{ikey} assigned, no invocation in 90 s: Jira keeps the unconfigured agent inactive" if ok else
                f"{ikey}: assign HTTP {code}, {len(calls)} invocation(s) reached the agent: the agent is active without "
                "configuration (supportsLifecycleState missing, or the install is not fresh: uninstall and install again)")
        record(project, "build.gate", ok, note)
        print(f"{'PASS' if ok else 'FAIL'}  build.gate  {note}")
        sys.exit(0 if ok else 1)

    text = log.read_text(errors="replace")
    configured = re.findall(r"configuration-state CONFIGURED -> HTTP (\d+)", text)
    ok = bool(configured) and configured[-1].startswith("2")
    record(project, "build.configured", ok, f"configuration-state CONFIGURED -> HTTP {configured[-1]}" if configured
           else "no CONFIGURED report in the log: save the agent's configuration page first")
    if not ok:
        sys.exit("FAIL  build.configured  save the configuration page first (references/build.md step 5)")
    print(f"PASS  build.configured  HTTP {configured[-1]}")

    start = len(text.splitlines())
    ikey = new_item(jira, key, f"{name}: mobile web logs users out after 5 minutes")
    jira.call("PUT", f"/rest/api/3/issue/{ikey}/assignee", {"accountId": agent["accountId"]})
    print(f"assigned {ikey}: https://{site}/browse/{ikey}", flush=True)
    deadline, task, lines = time.time() + args.timeout, None, []
    while time.time() < deadline:
        lines = log.read_text(errors="replace").splitlines()[start:]
        m = next((re.search(r"message accepted task=(\S+) .*invocationType=ISSUE_ASSIGNMENT", l) for l in lines
                  if "invocationType=ISSUE_ASSIGNMENT" in l), None)
        task = m.group(1) if m else task
        if task and any(task in l and re.search(r"-> TASK_STATE_(COMPLETED|FAILED)", l) for l in lines):
            break
        time.sleep(3)
    mine = [l for l in lines if task and task in l]
    working = [l for l in mine if "-> TASK_STATE_WORKING" in l]
    llm_calls = [l for l in lines if "llm call" in l]
    tools = [l for l in lines if "agent.logic tool " in l]
    done = any("-> TASK_STATE_COMPLETED" in l for l in mine)
    verified = any("invocation token verified" in l and "PRODUCTION" in l for l in lines)
    ok = bool(task) and verified and done and llm_calls and tools and len(working) >= 3
    note = (f"{ikey}: task {task}, {len(llm_calls)} model call(s), {len(tools)} tool call(s), "
            f"{len(working)} streamed updates, {'COMPLETED' if done else 'not completed'}")
    if not ok and any("TASK_STATE_FAILED" in l for l in mine):
        note += " — FAILED: " + next(l for l in mine if "TASK_STATE_FAILED" in l)[-160:]
    record(project, "build.loop", ok, note)
    print(f"{'PASS' if ok else 'FAIL'}  build.loop     {note}")

    code, data = jira.call("GET", f"/rest/api/3/issue/{ikey}/comment")
    comments = (data or {}).get("comments", []) if isinstance(data, dict) else []
    by_agent = [c for c in comments if (c.get("author") or {}).get("accountType") == "app"
                and "finished this task" in str(c.get("body"))]
    ok2 = bool(by_agent)
    note2 = (f"comment {by_agent[0]['id']} by {by_agent[0]['author'].get('displayName')} (app account)" if ok2
             else f"no 'finished this task' comment by an app account on {ikey} ({len(comments)} comments; write:jira-work "
                  "scope missing? upgrade the install and accept the new scope)")
    record(project, "build.comment", ok2, note2)
    print(f"{'PASS' if ok2 else 'FAIL'}  build.comment  {note2}")
    print(f"\nOpen https://{site}/browse/{ikey}: the Agent sessions panel shows the streamed steps and the answer; "
          "the comment shows the agent as its author.")
    sys.exit(0 if ok and ok2 else 1)


if __name__ == "__main__":
    main()
