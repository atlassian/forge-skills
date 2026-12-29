#!/usr/bin/env python3
"""Expose the local agent over HTTPS while testing on a site.

  dev_tunnel.py --project DIR [--environment production|development] [--port 8080] [--tool cloudflared|ngrok]
  dev_tunnel.py --project DIR --verify https://agent.example.com [--environment production]
  dev_tunnel.py --project DIR --stop      # stops this project's tunnel only (pids in .forge-remote-agent/tunnel.pid)

The second form starts nothing: it checks that an HTTPS URL you host reaches the agent (an unauthenticated
call must get 401 from an agent running with AUTH_MODE=fit) and saves it to forge-app/.env.<environment>.

Starts the tunnel, waits for its public URL, writes it to forge-app/.env.<environment> and the state
file, prints it, then keeps running until interrupted (run it in the background). A new URL means
the Forge app must be deployed again, because AGENT_BASE_URL is copied into the app at deploy time.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import os
import signal
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

STATE = Path(__file__).resolve().parent / "state.py"
CLOUDFLARE_URL = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def state(project: Path, *args: str) -> str:
    return subprocess.run([sys.executable, str(STATE), "--project", str(project), *args],
                          capture_output=True, text=True).stdout.strip()


def public_ips(host: str) -> list[str]:
    """Resolve through Cloudflare DNS-over-HTTPS: what Atlassian sees, even if local DNS lags or is filtered."""
    req = urllib.request.Request(f"https://cloudflare-dns.com/dns-query?name={host}&type=A",
                                 headers={"Accept": "application/dns-json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return [a["data"] for a in json.load(r).get("Answer", []) if a.get("type") == 1]
    except OSError:
        return []


def post_status(host: str, path: str, ip: str | None = None) -> int:
    """POST {} without a token over HTTPS and return the status code. With ip, connect to that address but keep
    host for TLS SNI and the Host header (like curl --resolve), so a lagging local DNS cannot skip the check."""
    ctx = ssl.create_default_context()
    with socket.create_connection((ip or host, 443), timeout=10) as raw:
        with ctx.wrap_socket(raw, server_hostname=host) as tls:
            tls.sendall((f"POST {path} HTTP/1.1\r\nHost: {host}\r\nContent-Type: application/json\r\n"
                         "Content-Length: 2\r\nConnection: close\r\n\r\n{}").encode())
            line = tls.makefile("rb").readline().decode(errors="replace")
    return int(line.split()[1])


def verify(url: str, timeout: float = 90) -> tuple[bool, str]:
    """An unauthenticated POST to <url>/a2a/json-rpc must reach the agent and get 401. Never passes without it."""
    parsed = urllib.parse.urlparse(url)
    host, path = parsed.hostname or "", (parsed.path.rstrip("/") + "/a2a/json-rpc")
    deadline, last = time.time() + timeout, ""
    while time.time() < deadline:
        ip, via = None, ""
        try:
            socket.getaddrinfo(host, 443)
        except socket.gaierror:
            ips = public_ips(host)
            if not ips:
                last = f"{host} does not resolve in local or public DNS yet"
                time.sleep(3)
                continue
            ip, via = ips[0], f" (via public DNS {ips[0]}; local DNS has not caught up, which does not affect Jira)"
        try:
            code = post_status(host, path, ip)
        except (OSError, ValueError, IndexError) as e:
            last = f"request failed: {e}"
            time.sleep(3)
            continue
        if code == 401:
            return True, "HTTP 401 without a token: reachable from the internet, auth on" + via
        if 200 <= code < 300:
            return False, f"HTTP {code} without a token: the agent runs with AUTH_MODE=none. Restart it with AUTH_MODE=fit."
        last = (f"HTTP {code}: the tunnel is up but cannot reach the local agent (is it running on that port?)"
                if code in (502, 503, 504, 530) else f"HTTP {code}")
        time.sleep(3)
    return False, last


def save_url(project: Path, environment: str, url: str) -> None:
    env_file = project / "forge-app" / f".env.{environment}"
    lines = env_file.read_text().splitlines() if env_file.exists() else []
    lines = [l for l in lines if not l.startswith("AGENT_BASE_URL=")] + [f"AGENT_BASE_URL={url}"]
    env_file.write_text("\n".join(lines) + "\n")
    state(project, "set", f"forge.base_url.{environment}={url}")


def ngrok_url(deadline: float) -> str | None:
    while time.time() < deadline:
        try:
            with urllib.request.urlopen("http://127.0.0.1:4040/api/tunnels", timeout=2) as r:
                for t in json.load(r).get("tunnels", []):
                    if t.get("public_url", "").startswith("https://"):
                        return t["public_url"]
        except OSError:
            pass
        time.sleep(0.5)
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=".", type=Path)
    ap.add_argument("--port", type=int)
    ap.add_argument("--tool", choices=["cloudflared", "ngrok"])
    ap.add_argument("--environment", default="production")
    ap.add_argument("--timeout", type=float, default=60)
    ap.add_argument("--verify", metavar="URL", help="check an HTTPS URL you host instead of starting a tunnel")
    ap.add_argument("--stop", action="store_true", help="stop the tunnel this script started for this project")
    args = ap.parse_args()
    project = args.project.resolve()
    pidfile = project / ".forge-remote-agent" / "tunnel.pid"

    if args.stop:
        if not pidfile.exists():
            sys.exit("no tunnel.pid for this project: nothing to stop")
        for pid in pidfile.read_text().split():
            try:
                os.kill(int(pid), signal.SIGTERM)
                print(f"stopped pid {pid}")
            except (ProcessLookupError, ValueError):
                pass
        pidfile.unlink()
        return

    if args.verify:
        if not args.verify.startswith("https://"):
            sys.exit("Jira only calls https:// URLs")
        ok, note = verify(args.verify)
        state(project, "test", "site.reachable", "pass" if ok else "fail", note)
        print(("OK    " if ok else "FAIL  ") + note)
        if ok:
            save_url(project, args.environment, args.verify.rstrip("/"))
            print(f"Saved to forge-app/.env.{args.environment}. Deploy so Jira uses it: forge_run.py --project {project} deploy")
        sys.exit(0 if ok else 1)

    saved_port = state(project, "get", "answers.agent_port")
    port = args.port or (int(saved_port) if saved_port.isdigit() else 8080)
    saved_tool = state(project, "get", "answers.dev_tunnel").strip('"')
    if saved_tool == "hosted" and not args.tool:
        sys.exit("answers.dev_tunnel is 'hosted': deploy the agent yourself, then run this with --verify https://<host>")
    tool = args.tool or (saved_tool if saved_tool in ("cloudflared", "ngrok") else "cloudflared")
    if shutil.which(tool) is None:
        sys.exit(f"{tool} is not installed; see references/environment.md")

    if tool == "cloudflared":
        proc = subprocess.Popen(["cloudflared", "--no-autoupdate", "tunnel", "--url", f"http://localhost:{port}"],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        url, deadline = None, time.time() + args.timeout
        while url is None and time.time() < deadline and proc.poll() is None:
            line = proc.stdout.readline()
            m = CLOUDFLARE_URL.search(line)
            url = m.group(0) if m else None
    else:
        proc = subprocess.Popen(["ngrok", "http", str(port), "--log", "stdout"], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        url = ngrok_url(time.time() + args.timeout)

    pidfile.parent.mkdir(parents=True, exist_ok=True)
    pidfile.write_text(f"{os.getpid()} {proc.pid}\n")
    if not url:
        proc.terminate()
        hint = (" This network probably blocks outbound TCP/UDP 7844; see references/reachability.md."
                if tool == "cloudflared" else " See references/reachability.md.")
        sys.exit(f"{tool} did not report a public URL within {args.timeout:.0f}s.{hint}")

    ok, note = verify(url)
    if not ok:
        proc.terminate()
        sys.exit(f"Tunnel URL {url} is not reachable: {note}")
    save_url(project, args.environment, url)
    state(project, "test", "site.reachable", "pass", note)
    print(url, flush=True)
    print("check: " + note, flush=True)
    print(f"Tunnel is up. Deploy so Jira uses this URL: forge_run.py --project {project} deploy", flush=True)

    signal.signal(signal.SIGTERM, lambda *_: proc.terminate())
    try:
        if tool == "cloudflared":
            for _ in proc.stdout:
                pass
        proc.wait()
    except KeyboardInterrupt:
        proc.terminate()


if __name__ == "__main__":
    main()
