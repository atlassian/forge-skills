#!/usr/bin/env python3
"""Resumable run state for the forge-remote-agent skill.

State lives in <project>/.forge-remote-agent/state.json. Only this script writes it.

  state.py --project DIR init
  state.py --project DIR show [--json]
  state.py --project DIR get answers.agent_name
  state.py --project DIR set answers.language=python forge.app_id=1234 ...
  state.py --project DIR phase scaffold
  state.py --project DIR test contract.send_message pass "optional note"
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import os
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
PHASES = [
    "resume",
    "questions",
    "environment",
    "scaffold",
    "local-test",
    "site-test",
    "share",
    "handoff",
    "build",
]


def skill_version() -> str:
    for line in (SKILL_DIR / "SKILL.md").read_text().splitlines():
        line = line.strip()
        if line.startswith("version:"):
            return line.split(":", 1)[1].strip().strip('"')
    return "unknown"


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def state_path(project: Path) -> Path:
    return project / ".forge-remote-agent" / "state.json"


def load(project: Path) -> dict | None:
    p = state_path(project)
    if not p.exists():
        return None
    return json.loads(p.read_text())


def save(project: Path, state: dict) -> None:
    p = state_path(project)
    p.parent.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = now()
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".state.", suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(state, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, p)


def parse_value(raw: str):
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def set_path(obj: dict, dotted: str, value) -> None:
    keys = dotted.split(".")
    for k in keys[:-1]:
        nxt = obj.get(k)
        if not isinstance(nxt, dict):
            nxt = {}
            obj[k] = nxt
        obj = nxt
    obj[keys[-1]] = value


def get_path(obj: dict, dotted: str):
    for k in dotted.split("."):
        if not isinstance(obj, dict) or k not in obj:
            return None
        obj = obj[k]
    return obj


def require(project: Path) -> dict:
    state = load(project)
    if state is None:
        sys.exit(f"No state at {state_path(project)}. Run: state.py --project {project} init")
    return state


# Evidence needed to ENTER each phase (what the previous phase must have produced). `phase --force` overrides.
GATES = {
    "environment": ["answers.agent_name", "answers.agent_description", "answers.language", "answers.site"],
    "scaffold": ["environment.ok"],
    "local-test": ["forge.app_id", "tests:manifest_validate", "tests:forge_lint"],
    "site-test": ["tests:unit", "tests:contract.send_message.assignment", "tests:contract.auth.rejects_unauthenticated"],
    "share": ["tests:site.assign", "tests:site.reply_in_jira"],
    "handoff": ["tests:site.assign", "tests:site.mention", "tests:site.reply_in_jira", "tests:site.chat"],
    "build": ["tests:site.assign"],
}
ENUMS = {"answers.site_kind": {"demo", "other"}, "answers.language": {"python", "typescript"}, "answers.dev_tunnel": {"cloudflared", "ngrok", "hosted"},
         "answers.auth_mode": {"fit", "none"}}


def missing_evidence(state: dict, phase: str) -> list[str]:
    out = []
    for need in GATES.get(phase, []):
        if need.startswith("tests:"):
            if ((state.get("tests") or {}).get(need[6:]) or {}).get("result") != "pass":
                out.append(f"passing test {need[6:]}")
        elif get_path(state, need) in (None, "", False, {}) and not (
                need == "answers.site" and get_path(state, "answers.demo_site")):
            out.append(need)
    return out


def validate(key: str, value) -> str | None:
    if key == "answers.agent_name" and not (isinstance(value, str) and 1 <= len(value) <= 30):
        return "agent_name must be 1 to 30 characters (Forge rejects longer names)"
    if key == "answers.site" and not (value == "none" or (isinstance(value, str)
                                      and re.fullmatch(r"[a-z0-9][a-z0-9-]*\.atlassian\.net", value))):
        return "site must look like <name>.atlassian.net (no https://, no path), or none"
    if key in ENUMS and value not in ENUMS[key]:
        return f"{key} must be one of {sorted(ENUMS[key])}"
    if key == "answers.agent_port" and not (isinstance(value, int) and 1024 <= value <= 65535):
        return "agent_port must be a number from 1024 to 65535"
    if "token" in key.lower() and not key.endswith("token_file"):
        return "never store a token in state: save the path to a file holding it as credentials.token_file"
    return None


def summary(state: dict) -> str:
    lines = [
        f"phase:          {state.get('phase')}",
        f"skill_version:  {state.get('skill_version')} (this skill: {skill_version()})",
        f"updated_at:     {state.get('updated_at')}",
    ]
    answers = state.get("answers") or {}
    if answers:
        lines.append("answers:        " + ", ".join(f"{k}={v}" for k, v in sorted(answers.items())))
    env = state.get("environment") or {}
    if env:
        bad = [k for k, v in (env.get("tools") or {}).items() if v.get("required") and v.get("status") != "ok"]
        lines.append(f"environment:    checked {env.get('checked_at')}; blocking: {', '.join(bad) or 'none'}")
    forge = state.get("forge") or {}
    if forge:
        lines.append("forge:          " + json.dumps(forge, sort_keys=True))
    tests = state.get("tests") or {}
    if tests:
        passed = sum(1 for t in tests.values() if t.get("result") == "pass")
        failed = [k for k, t in tests.items() if t.get("result") == "fail"]
        lines.append(f"tests:          {passed} pass, {len(failed)} fail{(' (' + ', '.join(failed) + ')') if failed else ''}")
    if state.get("last_error"):
        lines.append(f"last_error:     {state['last_error']}")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=".", type=Path)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sh = sub.add_parser("show")
    sh.add_argument("--json", action="store_true")
    g = sub.add_parser("get")
    g.add_argument("key")
    s = sub.add_parser("set")
    s.add_argument("pairs", nargs="+")
    ph = sub.add_parser("phase")
    ph.add_argument("name", choices=PHASES)
    ph.add_argument("--force", action="store_true", help="enter the phase without its evidence (say why in last_error)")
    t = sub.add_parser("test")
    t.add_argument("name")
    t.add_argument("result", choices=["pass", "fail", "skip"])
    t.add_argument("note", nargs="?", default="")
    args = ap.parse_args()
    project = args.project.resolve()

    if args.cmd == "init":
        if load(project) is not None:
            print(f"State already exists at {state_path(project)}; not overwriting.")
            return
        save(project, {
            "schema_version": 1,
            "skill_version": skill_version(),
            "created_at": now(),
            "phase": "questions",
            "answers": {},
            "environment": {},
            "forge": {},
            "tests": {},
        })
        gi = project / ".gitignore"
        existing = gi.read_text() if gi.exists() else ""
        if ".forge-remote-agent/" not in existing:
            with gi.open("a") as f:
                f.write(("" if existing.endswith("\n") or not existing else "\n") + ".forge-remote-agent/\n")
        print(f"Created {state_path(project)}")
        return

    if args.cmd == "show":
        state = load(project)
        if state is None:
            print("NO_STATE")
            return
        print(json.dumps(state, indent=2, sort_keys=True) if args.json else summary(state))
        return

    state = require(project)
    if args.cmd == "get":
        v = get_path(state, args.key)
        if v is None and args.key == "answers.site":  # projects from before 0.6.0
            v = get_path(state, "answers.demo_site")
        if v is None and args.key == "answers.site_kind" and get_path(state, "answers.demo_site"):
            v = "demo"
        print(json.dumps(v) if not isinstance(v, str) else v)
        return
    if args.cmd == "set":
        for pair in args.pairs:
            if "=" not in pair:
                sys.exit(f"Expected key=value, got {pair!r}")
            k, raw = pair.split("=", 1)
            if k.startswith("answers.credentials."):  # common slip: credentials live at the top level
                k = k[len("answers."):]
            if k == "answers.demo_site":  # older key: a demo site is one kind of test site
                k = "answers.site"
                if not get_path(state, "answers.site_kind"):
                    set_path(state, "answers.site_kind", "demo")
            value = parse_value(raw)
            problem = validate(k, value)
            if problem:
                sys.exit(f"Not saved: {problem}")
            set_path(state, k, value)
    elif args.cmd == "phase":
        missing = missing_evidence(state, args.name)
        if missing and not args.force:
            sys.exit(f"Cannot enter {args.name} yet. Missing: {', '.join(missing)}. "
                     "Finish the previous phase, or pass --force if the developer accepts skipping it.")
        state["phase"] = args.name
        state.pop("last_error", None)
    elif args.cmd == "test":
        tests = state.setdefault("tests", {})
        prev = tests.get(args.name)
        entry = {"result": args.result, "note": args.note, "at": now()}
        if prev:  # keep earlier attempts, so a later pass does not erase a failure
            entry["history"] = (prev.get("history") or []) + [{k: prev[k] for k in ("result", "note", "at") if k in prev}]
            entry["history"] = entry["history"][-5:]
        tests[args.name] = entry
    save(project, state)
    if args.cmd == "set":
        print("saved: " + ", ".join(p.split("=", 1)[0] for p in args.pairs))
    elif args.cmd == "phase":
        print(f"phase: {args.name}")
    else:
        print(f"{args.name}: {args.result}")


if __name__ == "__main__":
    main()
