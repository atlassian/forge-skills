#!/usr/bin/env python3
"""Check everything the forge-remote-agent skill needs before it scaffolds or deploys.

  detect_env.py --project DIR [--language python|typescript] [--write-state] [--json]

Checks: Node (the exact range Forge CLI 16 accepts), npm, Forge CLI (and that it actually runs),
Forge credentials, a Developer Space, Python, the agent port, the chosen tunnel and whether this
network lets it out, and the test site from the answers.
Exit code 0 when every required item is ok, 1 otherwise. Read-only: it never installs or creates.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from forge_run import find_node  # noqa: E402  (one Node choice for every script)

FORGE_MIN = (16, 0, 0)


def run(cmd: list[str], timeout: int = 30, env: dict | None = None) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
        return p.returncode, (p.stdout + p.stderr).strip()
    except FileNotFoundError:
        return 127, ""
    except subprocess.TimeoutExpired:
        return 124, "timeout"


def version_of(text: str) -> tuple[int, ...] | None:
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    if not m:
        return None
    return tuple(int(x) for x in m.groups() if x is not None)


def fmt(v: tuple[int, ...] | None) -> str | None:
    return ".".join(map(str, v)) if v else None


def item(status: str, required: bool, version=None, hint: str = "", detail: str = "") -> dict:
    return {"status": status, "required": required, "version": version, "hint": hint if status != "ok" else "", "detail": detail}


def state_get(project: Path, key: str) -> str:
    code, out = run([sys.executable, str(HERE / "state.py"), "--project", str(project), "get", key])
    out = out.strip()
    return "" if code != 0 or out in ("", "null") else out.strip('"')


def check_node() -> tuple[dict, Path | None]:
    """Same choice as forge_run.py: a Node Forge CLI 16 accepts, from PATH or ~/.nvm (no `nvm use` needed)."""
    bin_dir, note = find_node()
    if bin_dir is None:
        return item("too_old", True, hint=note), None
    return item("ok", True, note.lstrip("v"), detail=str(bin_dir)), bin_dir


def check_forge(bin_dir: Path | None) -> dict:
    if bin_dir is None:
        return item("missing", True, hint="fix the node row first")
    forge = bin_dir / "forge"
    if not forge.exists():
        return item("missing", True, hint=f"Forge CLI is not installed for Node in {bin_dir}. Ask first, then: "
                                          "forge_run.py --project PROJECT_DIR install-cli")
    code, out = run([str(forge), "--version"], timeout=60, env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"})
    v = version_of(out.splitlines()[-1] if out else "")
    if code != 0 or v is None:
        return item("error", True, detail=out[-200:], hint="`forge --version` failed; reinstall: forge_run.py install-cli")
    if v < FORGE_MIN:
        return item("too_old", True, fmt(v), hint="forge_run.py --project PROJECT_DIR install-cli (installs the latest)")
    return item("ok", True, fmt(v))


def check_login(project: Path) -> dict:
    code, out = run([sys.executable, str(HERE / "forge_run.py"), "--project", str(project), "whoami"], timeout=90)
    if code == 0 and "logged in" in out.lower():
        return item("ok", True, detail=next((l for l in out.splitlines() if "ogged in" in l), "").strip())
    return item("not_logged_in", True,
                hint="Create an API token at https://id.atlassian.com/manage-profile/security/api-tokens and save it in a "
                     "file only the developer can read. Then: state.py set credentials.email=\"<email>\" "
                     "credentials.token_file=\"<path>\" (or export FORGE_EMAIL and FORGE_API_TOKEN). Never paste the token in chat.")


def check_dev_space(project: Path) -> dict:
    code, out = run([sys.executable, str(HERE / "forge_run.py"), "--project", str(project), "raw", "--",
                     "developer-spaces", "list", "--non-interactive"], timeout=90)
    if "not currently a member" in out:
        return item("none", True, hint='Ask first, then: forge_run.py --project PROJECT_DIR raw -- developer-spaces create "<name>" '
                                       "--non-interactive (the creator becomes space admin and billing admin; a POC stays in the free tier)")
    ids = re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", out)
    if code == 0 and ids:
        return item("ok", True, detail=f"{len(set(ids))} space(s); first id {ids[0]}")
    return item("error", True, detail=out[-200:], hint="listing Developer Spaces failed; check the login row")


def _free(port: int) -> bool:
    """Free only if nothing answers on localhost (IPv4 or IPv6) and we can bind it. A bind on 0.0.0.0 alone can
    succeed on macOS while another process owns 127.0.0.1:<port>, and localhost traffic would still go there."""
    for fam, addr in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(fam, socket.SOCK_STREAM) as c:
                c.settimeout(0.5)
                if c.connect_ex((addr, port)) == 0:
                    return False
        except OSError:
            pass
    with socket.socket() as s:
        try:
            s.bind(("0.0.0.0", port))
            return True
        except OSError:
            return False


def check_port(port: int) -> dict:
    if _free(port):
        return item("ok", True, str(port))
    free = next((p for p in range(port + 1, port + 50) if _free(p)), None)
    return item("in_use", True, str(port),
                hint=f"Port {port} is taken. Use another: state.py set answers.agent_port={free} (before scaffolding), "
                     f"or start the agent with PORT={free} and pass --port {free} to the test and tunnel scripts.")


def check_egress(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=5):
            return True
    except OSError:
        return False


def check_tunnel(tunnel: str) -> dict:
    if tunnel == "cloudflared":
        if shutil.which("cloudflared") is None:
            return item("missing", True, hint="macOS `brew install cloudflared`; others "
                        "https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/")
        if not check_egress("region1.v2.argotunnel.com", 7844):
            return item("blocked", True, hint="This network blocks outbound TCP 7844, which cloudflared needs. "
                        "Use dev_tunnel=hosted (see references/reachability.md) or try ngrok.")
        return item("ok", True, detail="outbound 7844 open")
    if tunnel == "ngrok":
        if shutil.which("ngrok") is None:
            return item("missing", True, hint="https://ngrok.com/download, then `ngrok config add-authtoken <token>`")
        if not check_egress("connect.ngrok-agent.com", 443):
            return item("blocked", True, hint="Cannot reach connect.ngrok-agent.com:443. Use dev_tunnel=hosted.")
        return item("ok", True, detail="ngrok edge reachable (a firewall may still block it by category)")
    return item("ok", False, detail="hosted URL: verify it with dev_tunnel.py --verify <url> once deployed")


def check_site(site: str) -> dict:
    if not site or site.lower() == "none":
        return item("missing", True, hint="Need a Jira Cloud site with Rovo on where you are admin (\"Ask Rovo\" in Jira's top bar): "
                                          "state.py set answers.site=<name>.atlassian.net answers.site_kind=other. None? "
                                          "`forge site provision` gives a free 90-day demo site with Rovo (then answers.site_kind=demo)")
    try:
        with urllib.request.urlopen(f"https://{site}/status", timeout=15) as r:
            if r.status == 200:
                return item("ok", True, detail=site)
    except (urllib.error.URLError, OSError) as e:
        return item("unreachable", True, detail=str(e)[:120], hint=f"https://{site}/status did not answer; check the name")
    return item("unreachable", True, hint=f"https://{site}/status did not return 200")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=".", type=Path)
    ap.add_argument("--language", choices=["python", "typescript"])
    ap.add_argument("--write-state", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    project = args.project.resolve()

    language = args.language or state_get(project, "answers.language") or "python"
    tunnel = state_get(project, "answers.dev_tunnel") or "cloudflared"
    port_s = state_get(project, "answers.agent_port")
    port = int(port_s) if port_s.isdigit() else 8080
    site = state_get(project, "answers.site")

    tools: dict[str, dict] = {}
    tools["node"], bin_dir = check_node()
    tools["npm"] = item("ok", True, detail="ships with Node") if bin_dir and (bin_dir / "npm").exists() \
        else item("missing", True, hint="npm ships with Node.js")
    tools["forge"] = check_forge(bin_dir)
    if tools["forge"]["status"] == "ok":
        tools["forge_login"] = check_login(project)
    else:
        tools["forge_login"] = item("skipped", True, hint="checked once the forge row is ok")
    if tools["forge_login"]["status"] == "ok":
        tools["developer_space"] = check_dev_space(project)
    else:
        tools["developer_space"] = item("skipped", True, hint="checked once forge_login is ok")
    if language == "python":
        _, out = run([sys.executable, "--version"])
        v = version_of(out)
        tools["python"] = item("ok" if v and v >= (3, 10) else "too_old", True, fmt(v),
                               hint="Python 3.10+ (https://www.python.org/downloads/ or `uv python install 3.12`)")
    tools["agent_port"] = check_port(port)
    tools["tunnel"] = check_tunnel(tunnel)
    tools["site"] = check_site(site)

    result = {
        "checked_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "language": language, "tunnel": tunnel, "platform": sys.platform, "tools": tools,
    }
    blocking = [k for k, v in tools.items() if v["required"] and v["status"] != "ok"]
    result["ok"] = not blocking
    if args.write_state:
        run([sys.executable, str(HERE / "state.py"), "--project", str(project), "set", "environment=" + json.dumps(result)])

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{'item':<16} {'status':<14} {'version':<10} req  next step / detail")
        for k, v in tools.items():
            print(f"{k:<16} {v['status']:<14} {str(v.get('version') or '-'):<10} {'yes' if v['required'] else 'no ':<4} "
                  f"{v.get('hint') or v.get('detail', '')}")
        print("\nAll required items ready." if not blocking else f"\nBlocking: {', '.join(blocking)}")
    sys.exit(0 if not blocking else 1)


if __name__ == "__main__":
    main()
