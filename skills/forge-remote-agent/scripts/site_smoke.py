#!/usr/bin/env python3
"""Drive the installed agent on the test site through Jira's REST API and check the agent log.

  site_smoke.py --project DIR --agent-log agent/agent.log [--site X.atlassian.net] [--project-key KEY]

Acts as the developer, with their own Atlassian API token from FORGE_EMAIL / FORGE_API_TOKEN
(the same variables the Forge CLI uses). Steps:
  0. check the install landed on this site: the cloudId in the agent log's install event = /_edge/tenant_info
  1. find the agent's assignable account (not the app system user from /user/search)
  2. create a work item and assign it to the agent      -> log: verified token + ISSUE_ASSIGNMENT + terminal state
  3. post a comment that @mentions the agent              -> log: verified token + ISSUE_COMMENT_MENTION + terminal state
  4. assign a work item with no description               -> log: TASK_STATE_INPUT_REQUIRED
Results go to the state file as site.install_target / site.assign / site.mention / site.input_request.
Chat, answering the input request, and cancel still need the Jira UI (TESTING.md section 2). Stdlib only.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

STATE = Path(__file__).resolve().parent / "state.py"
TERMINAL = re.compile(r"-> TASK_STATE_(COMPLETED|FAILED|CANCELED|REJECTED|INPUT_REQUIRED|AUTH_REQUIRED)")


def state(project: Path, *args: str) -> str:
    return subprocess.run([sys.executable, str(STATE), "--project", str(project), *args],
                          capture_output=True, text=True).stdout.strip()


def credentials(project: Path) -> tuple[str | None, str | None]:
    """FORGE_EMAIL / FORGE_API_TOKEN, else credentials.email + credentials.token_file in state (same as forge_run.py)."""
    email, token = os.environ.get("FORGE_EMAIL"), os.environ.get("FORGE_API_TOKEN")
    if not email:
        email = state(project, "get", "credentials.email").strip('"')
        email = None if email in ("", "null") else email
    if not token:
        tf = state(project, "get", "credentials.token_file").strip('"')
        if tf and tf != "null" and Path(tf).expanduser().exists():
            token = Path(tf).expanduser().read_text().strip()
    return email, token


def record(project: Path, test: str, ok: bool, note: str) -> None:
    """Write each result as soon as it is known, so a later failure does not lose it."""
    state(project, "test", test, "pass" if ok else "fail", note)


class Jira:
    def __init__(self, site: str, email: str, token: str):
        self.base = f"https://{site}"
        self.auth = "Basic " + base64.b64encode(f"{email}:{token}".encode()).decode()

    def call(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(self.base + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": self.auth, "Accept": "application/json",
                                              "Content-Type": "application/json"})
        for attempt in (1, 2, 3):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    raw = r.read()
                    return r.status, json.loads(raw) if raw else None
            except urllib.error.HTTPError as e:
                return e.code, e.read().decode(errors="replace")[:300]
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                if attempt == 3:
                    return 0, f"network error after 3 tries: {e}"
                time.sleep(3)
        return 0, "unreachable"


def wait_for(log: Path, start: int, invocation: str, timeout: float, expect: set[str] | None = None) -> tuple[bool, str]:
    """Scan new log lines for: a verified token, an accepted message of this invocation type, a terminal state."""
    deadline, seen_verified, task = time.time() + timeout, False, None
    while time.time() < deadline:
        lines = log.read_text(errors="replace").splitlines()[start:]
        for line in lines:
            if "invocation token verified" in line and "PRODUCTION" in line:
                seen_verified = True
            m = re.search(r"message accepted task=(\S+) .*invocationType=" + invocation, line)
            if m:
                task = m.group(1)
            if task and task in line and TERMINAL.search(line):
                state_ = TERMINAL.search(line).group(1)
                if not seen_verified:
                    return False, f"task {task} reached {state_} but no 'invocation token verified ... PRODUCTION' line"
                if expect and state_ not in expect:
                    return False, f"task {task} -> {state_}, expected {'/'.join(sorted(expect))}"
                return True, f"verified token, task {task} -> {state_}"
        rejected = [l for l in lines if "rejected" in l]
        if rejected:
            return False, "agent rejected the call: " + rejected[-1][-200:]
        time.sleep(3)
    if task:
        return False, f"task {task} accepted but no terminal state within {timeout:.0f}s"
    return False, (f"no {invocation} call reached the agent within {timeout:.0f}s "
                   "(check AGENT_BASE_URL, the tunnel, and that the deploy ran after the URL changed)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--agent-log", type=Path, help="default: PROJECT/agent/agent.log")
    ap.add_argument("--site", help="defaults to answers.site")
    ap.add_argument("--project-key", help="Jira project to create the work item in; defaults to the first software/business project")
    ap.add_argument("--timeout", type=float, default=120)
    args = ap.parse_args()
    project = args.project.resolve()

    args.agent_log = args.agent_log or project / "agent" / "agent.log"
    email, token = credentials(project)
    if not email or not token:
        sys.exit("No Atlassian credentials: state.py set credentials.email=... credentials.token_file=... "
                 "(or export FORGE_EMAIL and FORGE_API_TOKEN).")
    site = args.site or state(project, "get", "answers.site").strip('"')
    name = state(project, "get", "answers.agent_name").strip('"')
    if not site or site == "null" or not name or name == "null":
        sys.exit("answers.site and answers.agent_name must be set (state.py set ...)")
    if not args.agent_log.exists():
        sys.exit(f"{args.agent_log} not found: start the agent with its output redirected there (agent/README.md)")
    jira = Jira(site, email, token)
    results = []

    try:
        with urllib.request.urlopen(f"https://{site}/_edge/tenant_info", timeout=15) as r:
            site_cloud = json.load(r).get("cloudId")
    except OSError as e:
        sys.exit(f"cannot read https://{site}/_edge/tenant_info: {e}")
    installs = re.findall(r"lifecycle avi:forge:(?:installed|upgraded):app cloudId=([0-9a-f-]+)", args.agent_log.read_text(errors="replace"))
    if not installs:
        saved = state(project, "get", "site.install_cloud_id").strip('"')
        installs = [saved] if saved and saved != "null" else []
    if not installs:
        sys.exit("no install event in the agent log yet (it can take a few minutes after `forge install`; "
                 "restart the agent with >> agent.log, not >, so the event is kept); run again later")
    state(project, "set", f"site.install_cloud_id={json.dumps(installs[-1])}")
    ok = installs[-1] == site_cloud
    results.append(("site.install_target", ok, f"install event cloudId {installs[-1]} {'=' if ok else '!='} {site} cloudId {site_cloud}"))
    record(project, *results[-1])
    if not ok:
        print(f"FAIL  the app was installed on another site (cloudId {installs[-1]}), not {site}. "
              "With site_kind demo, `--demo-site` targets the CLI account's own demo site; use site_kind other to install with --site.")

    key = args.project_key
    if not key:
        code, data = jira.call("GET", "/rest/api/3/project/search?maxResults=100")
        if code != 200:
            sys.exit(f"cannot list projects on {site}: HTTP {code} {data}")
        pick = [p for p in data["values"] if p.get("projectTypeKey") in ("software", "business")] or data["values"]
        if not pick:
            sys.exit("no Jira projects on this site; create one first")
        key = pick[0]["key"]

    # The name filter (?query=) can miss a newly installed agent for several minutes (about 8 observed) while the
    # unfiltered list already has it, so match the name in the unfiltered list and keep polling for a while.
    agent, deadline, code = None, time.time() + 600, 0
    while agent is None and time.time() < deadline:
        for start_at in range(0, 1000, 100):
            q = urllib.parse.urlencode({"project": key, "startAt": start_at, "maxResults": 100})
            code, users = jira.call("GET", f"/rest/api/3/user/assignable/search?{q}")
            page = users if isinstance(users, list) else []
            agent = next((u for u in page if isinstance(u, dict) and u.get("displayName") == name and u.get("accountType") == "app"), None)
            if agent or len(page) < 100:
                break
        if agent is None:
            print(f"'{name}' not assignable in {key} yet (HTTP {code}); new installs can take a few minutes. Waiting…", flush=True)
            time.sleep(20)
    if not agent:
        record(project, "site.assign", False, f"agent not assignable in {key} after 10 minutes")
        sys.exit(f"'{name}' is still not assignable in {key} after 10 minutes. Check `./with-env.sh production forge install list` "
                 "and the work item's assignee picker. (With the build stage, a NEVER_CONFIGURED agent is not assignable: configure it first.)")
    print(f"agent account {agent['accountId']} in project {key}")

    code, issue = jira.call("POST", "/rest/api/3/issue", {"fields": {
        "project": {"key": key}, "issuetype": {"name": "Task"}, "summary": f"{name} smoke test",
        "description": {"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [
            {"type": "text", "text": "Users are logged out after 5 minutes on mobile web. Summarize and suggest next steps."}]}]}}})
    if code != 201:
        sys.exit(f"cannot create a work item in {key}: HTTP {code} {issue}")
    ikey = issue["key"]
    print(f"created {ikey}: https://{site}/browse/{ikey}")

    start = len(args.agent_log.read_text(errors="replace").splitlines())
    code, _ = jira.call("PUT", f"/rest/api/3/issue/{ikey}/assignee", {"accountId": agent["accountId"]})
    ok, note = (False, f"assign failed: HTTP {code}") if code != 204 else wait_for(args.agent_log, start, "ISSUE_ASSIGNMENT", args.timeout)
    results.append(("site.assign", ok, note))
    record(project, *results[-1])

    start = len(args.agent_log.read_text(errors="replace").splitlines())
    code, _ = jira.call("POST", f"/rest/api/3/issue/{ikey}/comment", {"body": {"type": "doc", "version": 1, "content": [
        {"type": "paragraph", "content": [{"type": "mention", "attrs": {"id": agent["accountId"], "text": "@" + name}},
                                          {"type": "text", "text": " what should I do next on this work item?"}]}]}})
    ok, note = (False, f"comment failed: HTTP {code}") if code != 201 else wait_for(args.agent_log, start, "ISSUE_COMMENT_MENTION", args.timeout)
    results.append(("site.mention", ok, note))
    record(project, *results[-1])

    code, empty = jira.call("POST", "/rest/api/3/issue", {"fields": {
        "project": {"key": key}, "issuetype": {"name": "Task"}, "summary": f"{name} input request test"}})
    if code == 201:
        start = len(args.agent_log.read_text(errors="replace").splitlines())
        code, _ = jira.call("PUT", f"/rest/api/3/issue/{empty['key']}/assignee", {"accountId": agent["accountId"]})
        ok, note = (False, f"assign failed: HTTP {code}") if code != 204 else wait_for(
            args.agent_log, start, "ISSUE_ASSIGNMENT", args.timeout, expect={"INPUT_REQUIRED"})
        note += f" ({empty['key']}: answer it in Jira via 'Continue' on its Agent sessions card to finish TESTING.md S7)"
    else:
        ok, note = False, f"cannot create the empty work item: HTTP {code}"
    results.append(("site.input_request", ok, note))
    record(project, *results[-1])

    for test, ok, note in results:
        print(f"{'PASS' if ok else 'FAIL'}  {test:<19} {note}")
    print(f"\nNow look at https://{site}/browse/{ikey}: the 'Agent sessions' panel must show the agent's reply. "
          "The log proves the agent answered; only Jira proves the user sees it.")
    sys.exit(0 if all(ok for _, ok, _ in results) else 1)


if __name__ == "__main__":
    main()
