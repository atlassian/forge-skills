#!/usr/bin/env python3
"""Apply the build stage on top of a scaffolded, site-tested project (phase 8).

  build_stage.py --project DIR [--force] [--dry-run]

Adds, from assets/templates/build/:
  agent/app/{agent.py (replaced), llm.py, jira_tools.py, config_api.py, config_state.py}, agent/tests/test_build.py
  forge-app/src/frontend/index.jsx (UI Kit admin page)
and patches:
  forge-app/manifest.yml  configuration.supportsLifecycleState, jira:adminPage (useAsConfig), config-endpoint with
                          the app system token, the page resource, scope write:jira-work
  forge-app/package.json  @forge/react, @forge/bridge, react
  agent/.env              TENANT_SETUP_REQUIRED=true, AGENT_MODULE_KEY, LLM defaults
Every replaced or patched file is copied to .forge-remote-agent/backup-<time>/ first. Safe to run twice.
Python agents only for now. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
BUILD = SKILL / "assets" / "templates" / "build"
STATE = SKILL / "scripts" / "state.py"
DEPS = {"@forge/react": "^12.6.2", "@forge/bridge": "^7.5.1", "react": "^18.2.0"}
AGENT_FILES = ["agent.py", "llm.py", "jira_tools.py", "config_api.py", "config_state.py"]


def state(project: Path, *args: str) -> str:
    return subprocess.run([sys.executable, str(STATE), "--project", str(project), *args],
                          capture_output=True, text=True).stdout.strip()


def patch_manifest(text: str, agent_name: str) -> str:
    if "supportsLifecycleState" in text:
        return text
    lines = text.splitlines()
    out: list[str] = []
    for line in lines:
        if line == "  trigger:":
            out += ["      configuration:", "        supportsLifecycleState: true",
                    "  jira:adminPage:", "    - key: agent-config", f"      title: \"{agent_name} configuration\"",
                    "      resource: config-ui", "      render: native", "      resolver:",
                    "        endpoint: config-endpoint", "      useAsConfig: true"]
        if line == "remotes:":
            out += ["    - key: config-endpoint", "      remote: agent-remote", "      route:",
                    "        path: /atlassian/config", "      auth:", "        appSystemToken:", "          enabled: true"]
        out.append(line)
        if line.strip() == "- read:jira-work":
            out.append(line.replace("read:jira-work", "write:jira-work"))
    text = "\n".join(out) + "\n"
    text = text.rstrip("\n") + "\n  - key: config-ui\n    path: src/frontend/index.jsx\n"
    for needle in ("supportsLifecycleState: true", "jira:adminPage:", "key: config-endpoint", "write:jira-work", "key: config-ui"):
        if needle not in text:
            sys.exit(f"manifest.yml has an unexpected layout; could not add {needle!r}. Add it by hand (references/build.md).")
    return text


def set_env(text: str, values: dict) -> str:
    lines = text.splitlines()
    for k, v in values.items():
        lines = [l for l in lines if not l.startswith(f"{k}=")] + [f"{k}={v}"]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--force", action="store_true", help="apply even if phase 5 has not passed")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    project = args.project.resolve()
    agent, forge = project / "agent", project / "forge-app"

    lang = state(project, "get", "answers.language").strip('"')
    if lang != "python":
        sys.exit(f"The build stage supports the Python agent only (this project: {lang or 'unknown'}).")
    tests = json.loads(state(project, "get", "tests") or "{}") if state(project, "get", "tests") not in ("", "null") else {}
    if (tests.get("site.assign") or {}).get("result") != "pass" and not args.force:
        sys.exit("Phase 5 has not passed (no passing site.assign in state). Finish it first, or pass --force.")
    manifest = forge / "manifest.yml"
    m = re.search(r"rovo:agentConnector:\n\s+- key: (\S+)", manifest.read_text())
    if not m:
        sys.exit("cannot find the rovo:agentConnector module key in forge-app/manifest.yml")
    module_key = m.group(1)
    agent_name = state(project, "get", "answers.agent_name").strip('"')

    plan = [f"agent/app/{f}" for f in AGENT_FILES] + ["agent/tests/test_build.py", "agent/tests/conftest.py", "forge-app/src/frontend/index.jsx",
                                                      "forge-app/manifest.yml (patch)", "forge-app/package.json (patch)", "agent/.env (patch)"]
    if args.dry_run:
        print("Would write:\n  " + "\n  ".join(plan))
        return

    backup = project / ".forge-remote-agent" / f"backup-{time.strftime('%Y%m%d-%H%M%S')}"
    for rel in ["agent/app/agent.py", "forge-app/manifest.yml", "forge-app/package.json", "agent/.env"]:
        src = project / rel
        if src.exists():
            (backup / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, backup / rel)

    for f in AGENT_FILES:
        shutil.copy2(BUILD / "agent-python" / "app" / f, agent / "app" / f)
    for t in ("test_build.py", "conftest.py"):
        shutil.copy2(BUILD / "agent-python" / "tests" / t, agent / "tests" / t)
    (forge / "src" / "frontend").mkdir(parents=True, exist_ok=True)
    shutil.copy2(BUILD / "forge-app" / "src" / "frontend" / "index.jsx", forge / "src" / "frontend" / "index.jsx")

    manifest.write_text(patch_manifest(manifest.read_text(), agent_name))
    pkg_path = forge / "package.json"
    pkg = json.loads(pkg_path.read_text())
    pkg.setdefault("dependencies", {}).update(DEPS)
    pkg_path.write_text(json.dumps(pkg, indent=2) + "\n")
    env = agent / ".env"
    env.write_text(set_env(env.read_text() if env.exists() else "", {
        "TENANT_SETUP_REQUIRED": "true", "AGENT_MODULE_KEY": module_key,
        "LLM_DEFAULT_BASE_URL": "https://api.openai.com/v1", "LLM_DEFAULT_MODEL": "gpt-4o-mini"}))
    env_text = env.read_text()
    if "LLM_EXTRA_HEADERS" not in env_text:
        env.write_text(env_text + "# Extra headers for every model call, as a JSON object (e.g. OpenRouter attribution):\n"
                       "# LLM_EXTRA_HEADERS={\"HTTP-Referer\": \"https://example.com/my-agent\", \"X-OpenRouter-Title\": \"my-agent\"}\n")

    state(project, "set", f"build.applied={json.dumps(time.strftime('%Y-%m-%dT%H:%M:%S'))}",
          f"build.module_key={json.dumps(module_key)}", f"build.backup={json.dumps(str(backup))}")
    print(f"Build stage applied (module {module_key}). Backup of replaced files: {backup}")
    print(f"Next (references/build.md): agent_ctl.py --project {project} test; in forge-app/ npm install, validate, lint; "
          f"agent_ctl.py --project {project} restart --auth fit;\n"
          "deploy (the new write:jira-work scope makes this a major version, and lint does not show it):\n"
          f"  forge_run.py --project {project} deploy --approve MAJOR_VERSION_RULE\n"
          f"then a fresh install so the site starts NEVER_CONFIGURED: forge_run.py --project {project} reinstall")


if __name__ == "__main__":
    main()
