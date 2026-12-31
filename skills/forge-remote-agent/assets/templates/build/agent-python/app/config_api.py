"""The configuration endpoint behind the agent's Jira admin page (build stage).

The UI Kit page (forge-app/src/frontend/index.jsx) calls invokeRemote() on /atlassian/config. Forge signs
each call with a Forge Invocation Token and, because the endpoint enables auth.appSystemToken, adds the app
system token. Flow:

  GET    -> current state for this site (never returns the key, only its last 4 characters)
  POST   -> {baseUrl, model, apiKey?}: test the LLM, save per site, report CONFIGURED to Jira
  DELETE -> forget the key, report NOT_CONFIGURED (Jira pauses the agent and points admins back here)

Per-site settings live in DATA_DIR/tenant_config.json (mode 600). A POC store: use a secrets manager
before real customers. Never answer 401 here: invokeRemote reserves 401 for token failures.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from . import config_state, llm
from .config import Settings
from .installations import Installations

log = logging.getLogger("agent.config")
_lock = threading.Lock()


class TenantConfig:
    def __init__(self, data_dir: Path):
        self.path = data_dir / "tenant_config.json"

    def _read(self) -> dict:
        return json.loads(self.path.read_text()) if self.path.exists() else {}

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True))
        os.chmod(tmp, 0o600)
        tmp.replace(self.path)

    def get(self, cloud_id: str | None) -> dict | None:
        return self._read().get(cloud_id) if cloud_id else None

    def put(self, cloud_id: str, record: dict) -> None:
        with _lock:
            data = self._read()
            data[cloud_id] = record
            self._write(data)

    def clear_key(self, cloud_id: str) -> None:
        with _lock:
            data = self._read()
            if cloud_id in data:
                data[cloud_id].pop("apiKey", None)
                data[cloud_id]["disconnectedAt"] = int(time.time())
                self._write(data)


def llm_config_for(settings: Settings, cloud_id: str | None) -> llm.LlmConfig | None:
    rec = TenantConfig(settings.data_dir).get(cloud_id)
    if not rec or not rec.get("apiKey"):
        return None
    return llm.LlmConfig(base_url=rec["baseUrl"], model=rec["model"], api_key=rec["apiKey"])


def _public(rec: dict | None, settings: Settings) -> dict:
    rec = rec or {}
    key = rec.get("apiKey") or ""
    return {
        "configured": bool(key),
        "disconnected": bool(rec.get("disconnectedAt")) and not key,
        "baseUrl": rec.get("baseUrl") or os.environ.get("LLM_DEFAULT_BASE_URL", "https://api.openai.com/v1"),
        "model": rec.get("model") or os.environ.get("LLM_DEFAULT_MODEL", "gpt-4o-mini"),
        "keyHint": f"…{key[-4:]}" if len(key) >= 8 else "",
        "agentName": settings.agent_name,
    }


def routes(settings: Settings, authenticate, installations: Installations) -> list[Route]:
    store = TenantConfig(settings.data_dir)
    module_key = os.environ.get("AGENT_MODULE_KEY", "")

    async def endpoint(request: Request):
        inv = await authenticate(request)
        if inv is None:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        if not inv.cloud_id:
            return JSONResponse({"ok": False, "message": "no cloud id in the invocation token"})
        log.info("config %s cloudId=%s hasSystemToken=%s", request.method, inv.cloud_id, bool(inv.system_token))

        if request.method == "GET":
            return JSONResponse({"ok": True, **_public(store.get(inv.cloud_id), settings)})

        if request.method == "DELETE":
            store.clear_key(inv.cloud_id)
            installations.unconfigure(inv.cloud_id)
            ok, note = await config_state.report(inv, module_key, "NOT_CONFIGURED")
            return JSONResponse({"ok": ok, "state": "NOT_CONFIGURED", "message": note, **_public(store.get(inv.cloud_id), settings)})

        try:
            body = await request.json()
        except ValueError:
            return JSONResponse({"ok": False, "message": "body must be JSON"})
        old = store.get(inv.cloud_id) or {}
        base_url = (body.get("baseUrl") or "").strip()
        model = (body.get("model") or "").strip()
        api_key = (body.get("apiKey") or "").strip() or old.get("apiKey", "")
        if not base_url.startswith(("https://", "http://localhost", "http://127.0.0.1")) or not model or not api_key:
            return JSONResponse({"ok": False, "message": "base URL (https), model and API key are required"})

        cfg = llm.LlmConfig(base_url=base_url, model=model, api_key=api_key)
        ok, note = await llm.check(cfg)
        if not ok:
            log.warning("config rejected for cloudId=%s: LLM check failed: %s", inv.cloud_id, note)
            return JSONResponse({"ok": False, "message": f"Could not reach the model: {note}"})

        store.put(inv.cloud_id, {"baseUrl": base_url, "model": model, "apiKey": api_key,
                                 "installationId": inv.installation_id, "configuredAt": int(time.time()),
                                 "configuredBy": inv.principal})
        installations.configure(inv.cloud_id)
        reported, state_note = await config_state.report(inv, module_key, "CONFIGURED")
        msg = "Saved. The agent is active." if reported else f"Saved, but Jira did not accept the state update ({state_note})."
        return JSONResponse({"ok": reported, "state": "CONFIGURED" if reported else "UNKNOWN", "message": msg,
                             **_public(store.get(inv.cloud_id), settings)})

    return [Route("/atlassian/config", endpoint, methods=["GET", "POST", "DELETE"])]
