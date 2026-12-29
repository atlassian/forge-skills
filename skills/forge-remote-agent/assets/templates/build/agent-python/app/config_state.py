"""Report the agent's configuration state to Jira (Agent Configuration State API, Forge EAP).

With `configuration.supportsLifecycleState: true` on the rovo:agentConnector module, a new installation
starts as NEVER_CONFIGURED and Jira keeps the agent inactive (no assignment, no chat) until the app reports
CONFIGURED or CONFIGURED_WITH_WARNINGS. NOT_CONFIGURED pauses an agent that was configured before.

Auth: the app system token (x-forge-oauth-system) from a request on an endpoint with
auth.appSystemToken.enabled, sent as a bearer token; the site's cloud ID in x-cloudid. No extra scope.
Docs: https://developer.atlassian.com/platform/forge/apis-reference/agent-configuration-state-api/
"""
from __future__ import annotations

import logging

import httpx

from .auth import Invocation

log = logging.getLogger("agent.config_state")

API = "https://api.atlassian.com/forge/installation/v1/{installation_id}/agent/module/{module_key}/configuration-state"
STATES = {"CONFIGURED", "CONFIGURED_WITH_WARNINGS", "NOT_CONFIGURED"}


def installation_uuid(inv: Invocation) -> str | None:
    """The FIT carries app.installationId as an ARI: ari:cloud:ecosystem::installation/<uuid>."""
    return inv.installation_id.rsplit("/", 1)[-1] if inv.installation_id else None


async def report(inv: Invocation, module_key: str, state: str) -> tuple[bool, str]:
    if state not in STATES:
        return False, f"unsupported state {state}"
    inst = installation_uuid(inv)
    if not (inv.system_token and inst and inv.cloud_id):
        return False, "missing app system token, installation id or cloud id in this request"
    url = API.format(installation_id=inst, module_key=module_key)
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.put(url, json={"state": state}, headers={
                "Authorization": f"Bearer {inv.system_token}", "x-cloudid": inv.cloud_id,
                "Content-Type": "application/json", "Accept": "application/json"})
    except httpx.HTTPError as exc:
        log.warning("configuration-state %s failed: %s", state, type(exc).__name__)
        return False, type(exc).__name__
    ok = 200 <= resp.status_code < 300
    log.log(logging.INFO if ok else logging.WARNING, "configuration-state %s -> HTTP %s module=%s installation=%s %s",
            state, resp.status_code, module_key, inst, "" if ok else resp.text[:200])
    return ok, f"HTTP {resp.status_code}" + ("" if ok else f": {resp.text[:200]}")
