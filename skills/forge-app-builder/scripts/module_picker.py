#!/usr/bin/env python3
"""
Read-only helper for the guided Forge module picker.

Reads the bundled catalog at assets/module-picker/catalog.json and prints JSON.
It never writes files or selects anything on the user's behalf. Only the
`widget` command uses the network: it checks that the published copy of the
Claude view on cdn.jsdelivr.net matches this skill's copy byte-for-byte.

Usage (run from the skill directory):
    python3 -m scripts.module_picker products
    python3 -m scripts.module_picker modules --product jira
    python3 -m scripts.module_picker previews --product jira [--theme light|dark]
    python3 -m scripts.module_picker resolve --product jira --module jira:customField
    python3 -m scripts.module_picker fragment --product jira --host codex|claude|mcp
    python3 -m scripts.module_picker server
    python3 -m scripts.module_picker widget --product jira [--offline]
    python3 -m scripts.module_picker command --product jira --module jira:issuePanel [--ui-type ui-kit|custom-ui|none]
"""

import argparse
import hashlib
import json
import re
import shlex
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional

PICKER_DIR = Path(__file__).resolve().parent.parent / "assets" / "module-picker"
CATALOG_PATH = PICKER_DIR / "catalog.json"
THEMES = ("light", "dark")
HOSTS = ("codex", "claude", "mcp")
SERVER_PATH = PICKER_DIR / "server" / "mcp-server.cjs"
LOADER_PATH = PICKER_DIR / "ui" / "claude-loader.html"
CDN_BASE = "https://cdn.jsdelivr.net/gh"
UI_TYPES = ("ui-kit", "custom-ui", "none")
ATTRIBUTION_ENV = {"ATL_FORGE_ATTRIBUTION_SKILL_NAME": "forge-app-builder"}


class PickerError(ValueError):
    """Raised when a product, module, or option is not valid for the catalog."""


def load_catalog(path: Path = CATALOG_PATH) -> Dict:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def get_product(catalog: Dict, value: Optional[str]) -> Dict:
    """Find a product by id or label, ignoring case and surrounding whitespace."""
    wanted = str(value or "").strip().lower()
    for product in catalog["products"]:
        if wanted in (product["id"], product["label"].lower()):
            return product
    labels = ", ".join(p["label"] for p in catalog["products"])
    raise PickerError(f"Unknown product: {value!r}. Choose one of: {labels}.")


def get_modules(catalog: Dict, product: Optional[str]) -> List[Dict]:
    product_id = get_product(catalog, product)["id"]
    return [m for m in catalog["modules"] if m["productId"] == product_id]


def module_question(catalog: Dict, product: Optional[str]) -> str:
    entry = get_product(catalog, product)
    override = catalog.get("moduleQuestionOverrides", {}).get(entry["id"])
    return override or catalog["moduleQuestion"].format(product=entry["label"])


def previews(catalog: Dict, product: Optional[str], theme: str = "light",
             picker_dir: Path = PICKER_DIR) -> Dict:
    """Return the numbered choices and absolute wireframe paths for one product."""
    if theme not in THEMES:
        raise PickerError(f"Theme must be one of: {', '.join(THEMES)}.")
    entry = get_product(catalog, product)
    if not entry["wireframesIncluded"]:
        raise PickerError(
            f"No bundled wireframes for {entry['label']}. Offer text choices "
            f"verified against {entry['docs']}."
        )
    choices = [
        {
            "number": index,
            "name": module["name"],
            "moduleKey": module["key"],
            "subtitle": module["subtitle"],
            "description": module["description"],
            "path": str((picker_dir / module["assets"][theme]).resolve()),
        }
        for index, module in enumerate(get_modules(catalog, entry["id"]), start=1)
    ]
    return {
        "question": module_question(catalog, entry["id"]),
        "product": entry["label"],
        "theme": theme,
        "choices": choices,
    }


def resolve_selection(catalog: Dict, product: Optional[str], module: Optional[str]) -> Dict:
    """Build the canonical selection record for a product/module pair from the catalog."""
    entry = get_product(catalog, product)
    wanted = str(module or "").strip()
    for candidate in get_modules(catalog, entry["id"]):
        if wanted in (candidate["key"], candidate["id"]):
            return {
                "schemaVersion": catalog["schemaVersion"],
                "pickerVersion": catalog["version"],
                "productId": entry["id"],
                "product": entry["label"],
                "moduleId": candidate["id"],
                "moduleKey": candidate["key"],
                "moduleName": candidate["name"],
                "source": "bundled-catalog",
                "docs": candidate["docs"],
                "availability": candidate["availability"],
                "capabilityCheck": "pending",
            }
    raise PickerError(
        f"Module {module!r} is not in the bundled {entry['label']} catalog. "
        f"Verify it in official documentation ({entry['docs']}) before recording it."
    )


def fragment(catalog: Dict, product: Optional[str], host: str,
             picker_dir: Path = PICKER_DIR) -> Dict:
    """Return the absolute path of a product's prebuilt click-to-select view for a host."""
    if host not in HOSTS:
        raise PickerError(f"Host must be one of: {', '.join(HOSTS)}.")
    entry = get_product(catalog, product)
    if not entry["wireframesIncluded"]:
        raise PickerError(
            f"No clickable view for {entry['label']}. Offer text choices "
            f"verified against {entry['docs']}."
        )
    path = (picker_dir / "ui" / host / f"{entry['id']}.html").resolve()
    if not path.is_file():
        raise PickerError(f"Prebuilt view is missing: {path}")
    return {"product": entry["label"], "host": host, "path": str(path)}


def _git_commit(picker_dir: Path, *args: str) -> Optional[str]:
    try:
        done = subprocess.run(
            ["git", "-C", str(picker_dir), *args],
            capture_output=True, text=True, timeout=5, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    commit = done.stdout.strip()
    return commit if done.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", commit) else None


def cdn_refs(catalog: Dict, picker_dir: Path = PICKER_DIR, relative: Optional[str] = None) -> List[str]:
    """Refs to try on the CDN, most specific first.

    The last commit that changed the view stays valid while later commits touch other
    files, even before they're pushed. Then this checkout's HEAD, then the catalog's refs.
    """
    refs: List[str] = []
    candidates = []
    if relative:
        candidates.append(_git_commit(picker_dir, "log", "-1", "--format=%H", "--", relative))
    candidates.append(_git_commit(picker_dir, "rev-parse", "HEAD"))
    for commit in candidates:
        if commit and commit not in refs:
            refs.append(commit)
    for ref in catalog.get("cdn", {}).get("refs", []):
        if ref not in refs:
            refs.append(ref)
    return refs


def cdn_url(catalog: Dict, ref: str, relative: str) -> str:
    cdn = catalog["cdn"]
    return f"{CDN_BASE}/{cdn['repository']}@{ref}/{cdn['path']}/{relative}"


def fetch_bytes(url: str, timeout: float = 4.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "forge-app-builder-module-picker"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError:
        raise
    except urllib.error.URLError:
        # Some Python builds (python.org on macOS) don't use the system trust store,
        # so TLS-inspecting proxies fail here. curl uses the system store.
        curl = shutil.which("curl")
        if not curl:
            raise
        done = subprocess.run(
            [curl, "-fsSL", "--max-time", str(int(timeout)), "-A", "forge-app-builder-module-picker", url],
            capture_output=True, timeout=timeout + 2, check=False,
        )
        if done.returncode != 0:
            raise urllib.error.URLError(f"curl exit {done.returncode}: {done.stderr.decode(errors='replace').strip()}")
        return done.stdout


def _js_literal(value: str) -> str:
    return json.dumps(value).replace("</", "<\\/")


def widget(catalog: Dict, product: Optional[str], picker_dir: Path = PICKER_DIR,
           fetch: Callable[[str], bytes] = fetch_bytes,
           refs: Optional[Iterable[str]] = None, offline: bool = False) -> Dict:
    """Return a small CDN loader for Claude's widget, or the inline view when no published copy matches."""
    entry = get_product(catalog, product)
    view = fragment(catalog, entry["id"], "claude", picker_dir)
    local = Path(view["path"]).read_bytes()
    digest = hashlib.sha256(local).hexdigest()
    inline = {"mode": "inline", "product": entry["label"], "path": view["path"], "bytes": len(local)}
    if offline:
        return {**inline, "reason": "Network check skipped."}
    relative = f"ui/claude/{entry['id']}.html"
    tried = []
    for ref in (list(refs) if refs is not None else cdn_refs(catalog, picker_dir, relative)):
        url = cdn_url(catalog, ref, relative)
        try:
            remote = fetch(url)
        except (urllib.error.URLError, OSError, ValueError) as error:
            tried.append(f"{ref}: {error}")
            continue
        if hashlib.sha256(remote).hexdigest() != digest:
            tried.append(f"{ref}: the published copy differs from this skill's copy")
            continue
        names = ", ".join(
            f"{index}. {module['name']}"
            for index, module in enumerate(get_modules(catalog, entry["id"]), start=1)
        )
        fallback = f"The visual picker couldn't load here. Reply with a number or name: {names}."
        code = (
            (picker_dir / "ui" / "claude-loader.html").read_text(encoding="utf-8")
            .replace("__FORGE_PICKER_URL__", _js_literal(url))
            .replace("__FORGE_PICKER_SHA256__", _js_literal(digest))
            .replace("__FORGE_PICKER_FALLBACK__", _js_literal(fallback))
        )
        return {"mode": "loader", "product": entry["label"], "url": url, "sha256": digest,
                "bytes": len(code.encode("utf-8")), "code": code}
    return {**inline, "reason": "; ".join(tried) or "No CDN refs are configured."}


def module_add_command(catalog: Dict, product: Optional[str], module: Optional[str],
                       ui_type: str = "ui-kit") -> Dict:
    """Return the `forge module add` argv for a catalog choice: a dry run, then the real run."""
    if ui_type not in UI_TYPES:
        raise PickerError(f"UI type must be one of: {', '.join(UI_TYPES)}.")
    record = resolve_selection(catalog, product, module)
    entry = next(m for m in catalog["modules"] if m["id"] == record["moduleId"])
    module_type = entry.get("cliModuleType", entry["key"])
    apply = ["forge", "module", "add", "--module-type", module_type]
    if ui_type != "none":
        apply += ["--ui-type", ui_type]
    apply.append("--non-interactive")
    dry_run = apply + ["--dry-run"]
    show = ["forge", "module", "show", module_type]
    prefix = " ".join(f"{k}={v}" for k, v in ATTRIBUTION_ENV.items())
    return {
        "moduleKey": record["moduleKey"],
        "moduleType": module_type,
        "uiType": ui_type,
        "env": dict(ATTRIBUTION_ENV),
        "show": show,
        "dryRun": dry_run,
        "apply": apply,
        "display": {name: f"{prefix} {shlex.join(argv)}" for name, argv in
                    (("show", show), ("dryRun", dry_run), ("apply", apply))},
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only helper for the guided Forge module picker."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("products", help="List products for the first question")

    modules = commands.add_parser("modules", help="List bundled modules for a product")
    modules.add_argument("--product", required=True)

    preview = commands.add_parser("previews", help="Numbered choices with wireframe paths")
    preview.add_argument("--product", required=True)
    preview.add_argument("--theme", default="light", choices=THEMES)

    resolve = commands.add_parser("resolve", help="Canonical record for a product/module pair")
    resolve.add_argument("--product", required=True)
    resolve.add_argument("--module", required=True, help="Module key or catalog id")

    view = commands.add_parser("fragment", help="Path of a product's prebuilt clickable view")
    view.add_argument("--product", required=True)
    view.add_argument("--host", required=True, choices=HOSTS)

    commands.add_parser("server", help="Path and launch command for the MCP Apps server")

    loader = commands.add_parser("widget", help="Small CDN loader for Claude's widget, or the inline view")
    loader.add_argument("--product", required=True)
    loader.add_argument("--offline", action="store_true", help="Skip the CDN check and use the inline view")

    add = commands.add_parser("command", help="forge module add argv for a catalog choice")
    add.add_argument("--product", required=True)
    add.add_argument("--module", required=True, help="Module key or catalog id")
    add.add_argument("--ui-type", default="ui-kit", choices=UI_TYPES)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        catalog = load_catalog()
        if args.command == "products":
            result = {"question": catalog["question"], "products": catalog["products"]}
        elif args.command == "modules":
            result = get_modules(catalog, args.product)
        elif args.command == "previews":
            result = previews(catalog, args.product, args.theme)
        elif args.command == "fragment":
            result = fragment(catalog, args.product, args.host)
        elif args.command == "widget":
            result = widget(catalog, args.product, offline=args.offline)
        elif args.command == "command":
            result = module_add_command(catalog, args.product, args.module, args.ui_type)
        elif args.command == "server":
            server = str(SERVER_PATH.resolve())
            result = {"path": server, "command": "node", "args": [server], "requires": "Node.js 20+"}
        else:
            result = resolve_selection(catalog, args.product, args.module)
    except PickerError as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
