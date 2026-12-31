#!/usr/bin/env python3
"""Set up, test, start and stop the agent server of this project.

  agent_ctl.py --project DIR setup                      # venv + requirements (Python) or npm install (TypeScript)
  agent_ctl.py --project DIR test                       # unit tests; records `unit` (or `build.unit` after phase 8)
  agent_ctl.py --project DIR start --auth none|fit [--env KEY=VALUE ...]
  agent_ctl.py --project DIR restart [--auth ...] [--env ...]   # same port, so the tunnel and deployment stay valid
  agent_ctl.py --project DIR stop | status

Port: answers.agent_port. Output is APPENDED to agent/agent.log (the scripts read the install event from it, so it is
never truncated). The pid goes to .forge-remote-agent/agent.pid; stop uses it, then the port, never a name pattern.
`start` waits for /healthz and fails with the log tail if the agent does not come up. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = HERE / "state.py"


def state(project: Path, *args: str) -> str:
    return subprocess.run([sys.executable, str(STATE), "--project", str(project), *args],
                          capture_output=True, text=True).stdout.strip()


def sget(project: Path, key: str) -> str:
    v = state(project, "get", key)
    return "" if v in ("", "null") else v.strip('"')


def listening(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def healthy(port: int) -> dict | None:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=3) as r:
            return json.load(r)
    except (OSError, ValueError):
        return None


def child_env(extra: list[str], auth: str | None, port: int) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    env["PORT"] = str(port)
    if auth:
        env["AUTH_MODE"] = auth
    for kv in extra:
        k, _, v = kv.partition("=")
        env[k] = v
    return env


def node_bin() -> Path | None:
    sys.path.insert(0, str(HERE))
    from forge_run import find_node  # same Node choice as the Forge CLI
    return find_node()[0]


def setup(project: Path, lang: str) -> int:
    agent = project / "agent"
    if lang == "python":
        if not (agent / ".venv").exists():
            subprocess.run([sys.executable, "-m", "venv", ".venv"], cwd=agent, check=True)
        return subprocess.run([".venv/bin/pip", "install", "-q", "-r", "requirements-dev.txt"], cwd=agent).returncode
    nb = node_bin()
    return subprocess.run([str(nb / "npm") if nb else "npm", "install", "--no-audit", "--no-fund"], cwd=agent).returncode


def run_tests(project: Path, lang: str) -> int:
    agent = project / "agent"
    if lang == "python":
        if not (agent / ".venv").exists() and setup(project, lang):
            return 1
        p = subprocess.run([".venv/bin/python", "-m", "pytest", "-q"], cwd=agent, capture_output=True, text=True,
                           env={k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"})
    else:
        nb = node_bin()
        p = subprocess.run([str(nb / "npm") if nb else "npm", "test"], cwd=agent, capture_output=True, text=True)
    out = (p.stdout + p.stderr).strip()
    summary = next((l for l in reversed(out.splitlines()) if "passed" in l or "failed" in l or "pass" in l), out[-200:])
    name = "build.unit" if sget(project, "build.applied") else "unit"
    state(project, "test", name, "pass" if p.returncode == 0 else "fail", summary.strip()[:200])
    print(out[-3000:] if p.returncode else summary)
    print(f"{'PASS' if p.returncode == 0 else 'FAIL'}  {name}")
    return p.returncode


def start(project: Path, lang: str, auth: str | None, extra: list[str]) -> int:
    port = int(sget(project, "answers.agent_port") or 8080)
    if listening(port):
        h = healthy(port)
        sys.exit(f"port {port} is already in use" + (f" by an agent (authMode={h.get('authMode')}); use restart" if h else
                 " by another program: pick a free port (detect_env.py suggests one) before scaffolding"))
    agent = project / "agent"
    if lang == "python":
        if not (agent / ".venv").exists() and setup(project, lang):
            return 1
        cmd = [".venv/bin/python", "-m", "app.main"]
    else:
        nb = node_bin()
        cmd = [str(nb / "npm") if nb else "npm", "start"]
    log = open(agent / "agent.log", "a")
    log.write(f"\n--- agent_ctl start {time.strftime('%Y-%m-%d %H:%M:%S')} auth={auth or 'from .env'} {' '.join(extra)}\n")
    log.flush()
    proc = subprocess.Popen(cmd, cwd=agent, env=child_env(extra, auth, port), stdout=log, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, start_new_session=True)
    pidfile = project / ".forge-remote-agent" / "agent.pid"
    pidfile.parent.mkdir(exist_ok=True)
    pidfile.write_text(str(proc.pid))
    for _ in range(40):
        time.sleep(0.5)
        h = healthy(port)
        if h:
            print(f"agent up on port {port} (authMode={h.get('authMode')}, pid {proc.pid}); log: agent/agent.log")
            return 0
        if proc.poll() is not None:
            break
    tail = (agent / "agent.log").read_text(errors="replace").splitlines()[-15:]
    print("agent did not come up. Last log lines:\n" + "\n".join(tail))
    return 1


def stop(project: Path) -> int:
    port = int(sget(project, "answers.agent_port") or 8080)
    pidfile = project / ".forge-remote-agent" / "agent.pid"
    if pidfile.exists():
        try:
            os.killpg(int(pidfile.read_text().strip()), signal.SIGTERM)
        except (ProcessLookupError, ValueError, PermissionError):
            pass
        pidfile.unlink()
    for _ in range(20):
        if not listening(port):
            print(f"agent stopped (port {port} free)")
            return 0
        time.sleep(0.25)
    pids = subprocess.run(["lsof", "-ti", f"tcp:{port}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout.split()
    if pids and healthy(port):  # only kill what answers like our agent
        for pid in pids:
            os.kill(int(pid), signal.SIGTERM)
        time.sleep(1)
    print(f"port {port} {'free' if not listening(port) else 'STILL IN USE'}")
    return 0 if not listening(port) else 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("setup", "test", "stop", "status"):
        sub.add_parser(name)
    for name in ("start", "restart"):
        p = sub.add_parser(name)
        p.add_argument("--auth", choices=["none", "fit"])
        p.add_argument("--env", action="append", default=[], metavar="KEY=VALUE")
    args = ap.parse_args()
    project = args.project.resolve()
    lang = sget(project, "answers.language") or "python"

    if args.cmd == "setup":
        sys.exit(setup(project, lang))
    if args.cmd == "test":
        sys.exit(run_tests(project, lang))
    if args.cmd == "stop":
        sys.exit(stop(project))
    if args.cmd == "status":
        port = int(sget(project, "answers.agent_port") or 8080)
        h = healthy(port)
        print(f"port {port}: " + (f"agent up, authMode={h.get('authMode')}" if h else "no agent"))
        sys.exit(0 if h else 1)
    if args.cmd == "restart":
        stop(project)
    sys.exit(start(project, lang, args.auth, args.env))


if __name__ == "__main__":
    main()
