#!/usr/bin/env python3
"""Run the Forge CLI for this project with the right Node, credentials and AGENT_BASE_URL. Every Forge step goes here.

  forge_run.py --project DIR whoami | lint | install-list
  forge_run.py --project DIR deploy [--approve RULE ...]
  forge_run.py --project DIR install [--site X.atlassian.net] [--upgrade]
  forge_run.py --project DIR uninstall [--all]
  forge_run.py --project DIR reinstall
  forge_run.py --project DIR raw -- <any forge args>
  forge_run.py --project DIR install-cli            # npm install -g @forge/cli@latest under the chosen Node (ask first)

Node: the first Node that Forge CLI 16 accepts, from PATH or ~/.nvm/versions/node (no `nvm use` needed; it does not
survive between an agent's shell calls). Credentials: FORGE_EMAIL + FORGE_API_TOKEN from the environment, else
`credentials.email` + `credentials.token_file` in state (the token stays in that file; never in state or output).
Runs in forge-app/ with AGENT_BASE_URL from forge-app/.env.<environment> (default production).

deploy: stops with exit code 3 and an explanation when Forge asks for an approval; re-run with --approve RULE after
the developer agrees. install: on answers.site (--demo-site when answers.site_kind is demo); then waits for the install event in agent/agent.log and
records site.install_event, the installation id and (build stage) the configuration page URL. uninstall: watches
`install list` and stops the CLI once the install is gone (the CLI can hang for 10+ minutes after the work is done).
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = HERE / "state.py"

# @forge/cli 16.x "engines" (checked 2026-12-23 on 16.0.0-16.2.0). Anything else makes the CLI refuse to start.
NODE_OK = [((22, 23, 4), 22), ((24, 22, 1), 24), ((26, 12, 1), None)]

APPROVALS = {
    "SYSTEM_USER_CHANGE_RULE": "first deploy of an agent connector: users will @mention the agent itself, not the app's "
                               "system user. Expected; nothing changes for installed sites.",
    "MAJOR_VERSION_RULE": "this deploy is a new major version, usually because scopes changed (the build stage adds "
                          "write:jira-work). Installed sites must accept the new scopes before the change applies "
                          "(forge install --upgrade, or a fresh install).",
}


def state(project: Path, *args: str) -> str:
    return subprocess.run([sys.executable, str(STATE), "--project", str(project), *args],
                          capture_output=True, text=True).stdout.strip()


def sget(project: Path, key: str) -> str:
    v = state(project, "get", key)
    return "" if v in ("", "null") else v.strip('"')


def version(text: str) -> tuple[int, int, int] | None:
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    return tuple(int(x) for x in m.groups()) if m else None


def node_ok(v: tuple[int, int, int] | None) -> bool:
    return bool(v) and any(v >= lo and (major is None or v[0] == major) for lo, major in NODE_OK)


def find_node() -> tuple[Path | None, str]:
    """A Node bin dir that Forge CLI 16 accepts: PATH first, then ~/.nvm/versions/node, newest first."""
    seen, candidates = [], []
    if shutil.which("node"):
        candidates.append(Path(shutil.which("node")).parent)
    nvm = Path.home() / ".nvm" / "versions" / "node"
    if nvm.is_dir():
        candidates += sorted((p / "bin" for p in nvm.iterdir() if (p / "bin" / "node").exists()),
                             key=lambda p: version(p.parent.name) or (0, 0, 0), reverse=True)
    for bin_dir in candidates:
        try:
            out = subprocess.run([str(bin_dir / "node"), "--version"], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.TimeoutExpired):
            continue
        seen.append(f"{out.strip()} ({bin_dir})")
        if node_ok(version(out)):
            return bin_dir, out.strip()
    return None, "no Node that Forge CLI 16 accepts (^22.23.4, ^24.22.1, >=26.12.1). Found: " + (", ".join(seen) or "none") \
        + ". Install one: `nvm install 24`."


NEEDS_URL = {"lint", "deploy", "install", "uninstall", "tunnel"}


def forge_env(project: Path, environment: str = "production", require_url: bool = True) -> tuple[dict, Path]:
    bin_dir, note = find_node()
    if bin_dir is None:
        sys.exit(note)
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    if not env.get("FORGE_API_TOKEN"):
        token_file = sget(project, "credentials.token_file") or env.get("FORGE_API_TOKEN_FILE", "")
        if token_file and Path(token_file).expanduser().exists():
            env["FORGE_API_TOKEN"] = Path(token_file).expanduser().read_text().strip()
    if not env.get("FORGE_EMAIL"):
        env["FORGE_EMAIL"] = sget(project, "credentials.email")
    if not env.get("FORGE_EMAIL"):
        env.pop("FORGE_EMAIL")
    env_file = project / "forge-app" / f".env.{environment}"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    if require_url and not env.get("AGENT_BASE_URL", "").startswith("https://"):
        sys.exit(f"AGENT_BASE_URL in {env_file} must be an https:// URL (dev_tunnel.py writes it)")
    return env, bin_dir


def forge_bin(bin_dir: Path) -> str:
    f = bin_dir / "forge"
    if not f.exists():
        sys.exit(f"Forge CLI is not installed for the Node in {bin_dir}. Ask the developer, then: "
                 "forge_run.py --project DIR install-cli")
    return str(f)


HUNG = 124  # exit code run_forge returns when the CLI went silent for idle_timeout seconds


def run_forge(project: Path, args: list[str], environment: str = "production", stream: bool = True,
              idle_timeout: float | None = None, stop_when=None) -> tuple[int, str]:
    """Run the Forge CLI. idle_timeout: kill it after that many seconds without output (a deploy once sat 11 minutes
    at "Running forge lint..." and then failed with "fetch failed"). stop_when: a callable polled every 5 s; when it
    returns True the CLI is stopped and 0 returned (the platform finished, the CLI is still waiting)."""
    env, bin_dir = forge_env(project, environment, require_url=bool(args) and args[0] in NEEDS_URL)
    cmd = [forge_bin(bin_dir), *args]
    cwd = project / "forge-app" if (project / "forge-app").is_dir() else project
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
    lines: queue.Queue = queue.Queue()
    threading.Thread(target=lambda: [lines.put(l) for l in proc.stdout] and None, daemon=True).start()
    out, last_output, last_check = [], time.time(), 0.0
    while True:
        try:
            line = lines.get(timeout=1)
            out.append(line)
            last_output = time.time()
            if stream:
                print(line, end="", flush=True)
            continue
        except queue.Empty:
            pass
        if proc.poll() is not None and lines.empty():
            break
        now = time.time()
        if stop_when and now - last_check >= 5:
            last_check = now
            if stop_when():
                proc.kill()
                proc.wait()
                return 0, "".join(out)
        if idle_timeout and now - last_output > idle_timeout:
            proc.kill()
            proc.wait()
            print(f"\n[forge_run] no output for {int(idle_timeout)} s: stopped the CLI", flush=True)
            return HUNG, "".join(out)
    return proc.wait(), "".join(out)


def install_ids(project: Path) -> list[str]:
    code, out = run_forge(project, ["install", "list", "--non-interactive"], stream=False)
    return re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", out) if code == 0 else []


def wait_install_event(project: Path, log: Path, start_lines: int, timeout: float = 360) -> str | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if log.exists():
            for line in log.read_text(errors="replace").splitlines()[start_lines:]:
                m = re.search(r"lifecycle avi:forge:installed:app cloudId=(\S+) installationId=(\S+)", line)
                if m:
                    return line
        time.sleep(5)
    return None


def cmd_deploy(project: Path, approve: list[str]) -> int:
    args = ["deploy", "-e", "production", "--non-interactive"]
    for rule in approve:
        args += ["--approve", rule]
    code, out = run_forge(project, args, idle_timeout=360)
    if code == HUNG:
        print("[forge_run] deploy went silent (seen: stuck at 'Running forge lint...', then 'fetch failed'); retrying once", flush=True)
        code, out = run_forge(project, args, idle_timeout=360)
        if code == HUNG:
            print("deploy hung twice: check `forge_run.py raw -- deploy list -e production` and the network, then retry")
            return 1
    rules = sorted(set(re.findall(r"\b([A-Z][A-Z_]+_RULE)\b", out)) - set(approve))
    if code != 0 and rules:
        print("\nAPPROVAL NEEDED — explain to the developer, then re-run with --approve:")
        for r in rules:
            print(f"  {r}: {APPROVALS.get(r, 'unknown rule: read the Forge output above')}")
        print(f"  forge_run.py --project {project} deploy " + " ".join(f"--approve {r}" for r in rules + approve))
        return 3
    return code


def cmd_install(project: Path, site: str | None, upgrade: bool) -> int:
    log = project / "agent" / "agent.log"
    start = len(log.read_text(errors="replace").splitlines()) if log.exists() else 0
    args = ["install", "-e", "production", "--product", "jira", "--non-interactive"]
    if not site:
        target = sget(project, "answers.site")
        if not target or target == "none":
            sys.exit("no test site: state.py set answers.site=<name>.atlassian.net answers.site_kind=demo|other")
        use_demo = sget(project, "answers.site_kind") == "demo"
    else:
        target, use_demo = site, False
    # --demo-site targets the demo site of the account the CLI is logged in as; any other site needs --site.
    args += (["--demo-site"] if use_demo else ["--site", target]) + (["--upgrade"] if upgrade else [])

    def event_arrived() -> bool:
        if upgrade or not log.exists():
            return False
        return any("lifecycle avi:forge:installed:app" in l for l in log.read_text(errors="replace").splitlines()[start:])

    code, out = run_forge(project, args, idle_timeout=600, stop_when=event_arrived)
    if code != 0:
        return code
    m = re.search(r"https://(\S+?)/jira/settings/apps/([0-9a-f-]{36})/([0-9a-f-]{36})", out)
    if m:
        url = f"https://{m.group(1)}/jira/settings/apps/configure/{m.group(2)}/{m.group(3)}"
        state(project, "set", f"forge.config_url={json.dumps(url)}", f"forge.environment_id={json.dumps(m.group(3))}")
        print(f"configuration page (build stage): {url}")
    if upgrade:
        return 0
    print("waiting for the install event in agent/agent.log (usually 30 s to 3 min)…", flush=True)
    line = wait_install_event(project, log, start)
    if line:
        state(project, "test", "site.install_event", "pass", line.split("INFO", 1)[-1].strip()[:200])
        state(project, "set", f"forge.installation_id={json.dumps(line.rsplit('installationId=', 1)[-1].strip())}")
        print("PASS  site.install_event  " + line.strip()[-160:])
        return 0
    state(project, "test", "site.install_event", "fail", "no install event within 6 minutes")
    print("FAIL  site.install_event  none within 6 minutes: is the agent running with AUTH_MODE=fit and the tunnel up? "
          "Was the app deployed after the URL last changed?")
    return 1


def cmd_uninstall(project: Path, all_installs: bool) -> int:
    ids = install_ids(project)
    if not ids:
        print("not installed anywhere")
        return 0
    for iid in (ids if all_installs else ids[:1]):
        # The CLI can keep waiting 10+ minutes after the platform finished: stop it once `install list` drops the id.
        code, _ = run_forge(project, ["uninstall", "-i", iid, "--non-interactive"], idle_timeout=900,
                            stop_when=lambda: iid not in install_ids(project))
        if iid in install_ids(project):
            print(f"{iid}: still installed (CLI exit {code}); check the developer console")
            return 1
        print(f"uninstalled {iid}")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("whoami", "lint", "install-list", "install-cli", "reinstall"):
        sub.add_parser(name)
    d = sub.add_parser("deploy")
    d.add_argument("--approve", action="append", default=[])
    i = sub.add_parser("install")
    i.add_argument("--site")
    i.add_argument("--upgrade", action="store_true")
    u = sub.add_parser("uninstall")
    u.add_argument("--all", action="store_true")
    r = sub.add_parser("raw")
    r.add_argument("rest", nargs=argparse.REMAINDER)
    args = ap.parse_args()
    project = args.project.resolve()

    if args.cmd == "install-cli":
        bin_dir, note = find_node()
        if bin_dir is None:
            sys.exit(note)
        cache = os.environ.get("NPM_CONFIG_CACHE")
        cmd = [str(bin_dir / "npm"), "install", "-g", "@forge/cli@latest", "--no-audit", "--no-fund"] + (["--cache", cache] if cache else [])
        print("running: " + " ".join(cmd), flush=True)
        sys.exit(subprocess.run(cmd, env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}).returncode)
    if args.cmd == "whoami":
        sys.exit(run_forge(project, ["whoami", "--non-interactive"])[0])
    if args.cmd == "lint":
        code, out = run_forge(project, ["lint", "--non-interactive"])
        only_approval = "0 errors" in out and "approval" in out
        if code == 0 or only_approval:
            state(project, "test", "forge_lint", "pass", "no findings" if code == 0 else "only an approval (deploy will ask)")
            sys.exit(0)
        state(project, "test", "forge_lint", "fail", out.strip().splitlines()[-1][:200] if out.strip() else "failed")
        sys.exit(code)
    if args.cmd == "install-list":
        sys.exit(run_forge(project, ["install", "list", "--non-interactive"])[0])
    if args.cmd == "deploy":
        sys.exit(cmd_deploy(project, args.approve))
    if args.cmd == "install":
        sys.exit(cmd_install(project, args.site, args.upgrade))
    if args.cmd == "uninstall":
        sys.exit(cmd_uninstall(project, args.all))
    if args.cmd == "reinstall":
        old = sget(project, "forge.installation_id")
        if cmd_uninstall(project, True):
            sys.exit(1)
        code = cmd_install(project, None, False)
        new = sget(project, "forge.installation_id")
        if code == 0 and old and new and old != new:
            state(project, "test", "site.reinstall", "pass", f"installationId {old[:8]} -> {new[:8]}")
            print(f"PASS  site.reinstall  {old[:8]} -> {new[:8]}")
        sys.exit(code)
    if args.cmd == "raw":
        rest = args.rest[1:] if args.rest[:1] == ["--"] else args.rest
        sys.exit(run_forge(project, rest)[0])


if __name__ == "__main__":
    main()
