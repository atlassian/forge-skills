#!/usr/bin/env python3
"""Generate the Forge app and the agent server from the answers in the state file.

  scaffold.py --project DIR [--force] [--dry-run]
  scaffold.py --project DIR --sync-app-id     # after `forge register`: copy app.id into agent/.env and state
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL_DIR / "assets" / "templates"
STATE = SKILL_DIR / "scripts" / "state.py"
RENAMES = {"env.example": ".env.example", "env.development": ".env.development", "env.production": ".env.production"}
GITIGNORE = [".env", ".env.*", "!.env.example", "node_modules/", ".venv/", "__pycache__/", "data/", "dist/", "*.log", ".forge-remote-agent/"]
APP_ID_RE = re.compile(r"ari:cloud:ecosystem::app/([0-9a-f-]{36})")
PLACEHOLDER_APP_ID = "00000000-0000-0000-0000-000000000000"


def state_cmd(project: Path, *args: str) -> str:
    p = subprocess.run([sys.executable, str(STATE), "--project", str(project), *args], capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(p.stderr.strip() or p.stdout.strip())
    return p.stdout.strip()


def load_state(project: Path) -> dict:
    out = state_cmd(project, "show", "--json")
    if out == "NO_STATE":
        sys.exit("No state yet: run state.py init and the questions phase first.")
    return json.loads(out)


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:40].strip("-") or "remote-agent"


def validate(answers: dict) -> list[str]:
    errors = []
    name = answers.get("agent_name", "")
    if not name or len(name) > 30:
        errors.append("answers.agent_name must be 1-30 characters (Forge rejects longer names at deploy time)")
    if not answers.get("agent_description"):
        errors.append("answers.agent_description is required")
    if answers.get("language") not in ("python", "typescript"):
        errors.append("answers.language must be python or typescript")
    if answers.get("auth_mode", "fit") not in ("fit", "none"):
        errors.append("answers.auth_mode must be fit or none")
    return errors


def values(state: dict) -> dict:
    a = state["answers"]
    name = a["agent_name"]
    slug = a.get("app_slug") or slugify(name)
    return {
        "AGENT_NAME": name,
        "AGENT_NAME_YAML": json.dumps(name),
        "AGENT_NAME_JSON": json.dumps(name)[1:-1],
        "AGENT_NAME_ENV": name.replace("\n", " "),
        "AGENT_DESCRIPTION_YAML": json.dumps(a["agent_description"]),
        "AGENT_KEY": slug,
        "APP_SLUG": slug,
        "STREAMING": "true" if a.get("streaming", True) else "false",
        "AUTH_MODE": a.get("auth_mode", "fit"),
        "AGENT_PORT": str(a.get("agent_port", 8080)),
        "FORGE_APP_ID": (state.get("forge") or {}).get("app_id", ""),
    }


def render(text: str, vals: dict) -> str:
    for k, v in vals.items():
        text = text.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{[A-Z_]+\}\}", text)
    if left:
        raise ValueError(f"unfilled placeholders: {sorted(set(left))}")
    return text


def plan(src_root: Path, dst_root: Path) -> list[tuple[Path, Path]]:
    pairs = []
    for src in sorted(src_root.rglob("*")):
        if src.is_dir() or "__pycache__" in src.parts:
            continue
        rel = src.relative_to(src_root)
        rel = rel.with_name(RENAMES.get(rel.name, rel.name))
        pairs.append((src, dst_root / rel))
    return pairs


def write(pairs, vals, force: bool, dry: bool) -> list[str]:
    written, skipped = [], []
    for src, dst in pairs:
        if dst.exists() and not force:
            skipped.append(str(dst))
            continue
        if dry:
            written.append(str(dst))
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            text = src.read_text()
        except UnicodeDecodeError:
            shutil.copy2(src, dst)
        else:
            dst.write_text(render(text, vals))
            shutil.copymode(src, dst)
        written.append(str(dst))
    if skipped:
        print("Kept existing files (use --force to overwrite):\n  " + "\n  ".join(skipped))
    return written


def update_gitignore(project: Path) -> None:
    gi = project / ".gitignore"
    lines = gi.read_text().splitlines() if gi.exists() else []
    missing = [l for l in GITIGNORE if l not in lines]
    if missing:
        gi.write_text("\n".join(lines + missing) + "\n")


def sync_app_id(project: Path) -> None:
    manifest = project / "forge-app" / "manifest.yml"
    m = APP_ID_RE.search(manifest.read_text())
    if not m or m.group(1) == PLACEHOLDER_APP_ID:
        sys.exit("manifest.yml still has the placeholder app id: run `forge register` in forge-app/ first.")
    app_id = m.group(1)
    env = project / "agent" / ".env"
    if not env.exists():
        shutil.copy(project / "agent" / ".env.example", env)
    lines = env.read_text().splitlines()
    lines = [l for l in lines if not l.startswith("FORGE_APP_ID=")] + [f"FORGE_APP_ID={app_id}"]
    env.write_text("\n".join(lines) + "\n")
    state_cmd(project, "set", f"forge.app_id={app_id}")
    print(f"app id {app_id} saved to state and agent/.env")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=".", type=Path)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--sync-app-id", action="store_true")
    args = ap.parse_args()
    project = args.project.resolve()

    if args.sync_app_id:
        sync_app_id(project)
        return

    state = load_state(project)
    errors = validate(state.get("answers") or {})
    if errors:
        sys.exit("Fix these answers first:\n- " + "\n- ".join(errors))
    vals = values(state)
    lang = state["answers"]["language"]

    pairs = plan(TEMPLATES / "forge-app", project / "forge-app")
    pairs += plan(TEMPLATES / f"agent-{lang}", project / "agent")
    pairs.append((TEMPLATES / "TESTING.md", project / "TESTING.md"))
    written = write(pairs, vals, args.force, args.dry_run)

    if not args.dry_run:
        env_example = project / "agent" / ".env.example"
        env = project / "agent" / ".env"
        if env_example.exists() and not env.exists():
            shutil.copy(env_example, env)
            written.append(str(env))
        update_gitignore(project)
        state_cmd(project, "set", f"scaffold.files={json.dumps(len(written))}", f"scaffold.language={lang}")
    print(f"{'Would write' if args.dry_run else 'Wrote'} {len(written)} files under {project}")


if __name__ == "__main__":
    main()
