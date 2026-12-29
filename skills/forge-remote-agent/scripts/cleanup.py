#!/usr/bin/env python3
"""End a test session for this project only: uninstall the app everywhere, stop the agent, stop the tunnel.

  cleanup.py --project DIR [--keep-install]

Touches nothing outside this project (pidfiles and the project's own app). Test work items stay on the site.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(*args: str) -> int:
    print("$ " + " ".join(Path(a).name if a.endswith(".py") else a for a in args), flush=True)
    return subprocess.run([sys.executable, *args]).returncode


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--keep-install", action="store_true")
    args = ap.parse_args()
    p = str(args.project.resolve())
    rc = 0
    if not args.keep_install:
        rc |= run(str(HERE / "forge_run.py"), "--project", p, "uninstall", "--all")
    rc |= run(str(HERE / "agent_ctl.py"), "--project", p, "stop")
    if (args.project / ".forge-remote-agent" / "tunnel.pid").exists():
        rc |= run(str(HERE / "dev_tunnel.py"), "--project", p, "--stop")
    sys.exit(rc)


if __name__ == "__main__":
    main()
