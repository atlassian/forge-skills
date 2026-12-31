"""Calls back to Jira as the invoking user (x-forge-oauth-user), so the agent sees only what they can see."""
from __future__ import annotations

import logging

import httpx

from .auth import Invocation

log = logging.getLogger("agent.jira")


def _base_url(inv: Invocation) -> str | None:
    if inv.api_base_url:
        return inv.api_base_url.rstrip("/")
    if inv.cloud_id:
        return f"https://api.atlassian.com/ex/jira/{inv.cloud_id}"
    return None


async def read_status(inv: Invocation, issue_id_or_key: str) -> str:
    base = _base_url(inv)
    if not inv.user_token or not base:
        return "not read (no user token or site in this request; expected when testing locally)"
    url = f"{base}/rest/api/3/issue/{issue_id_or_key}"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                url,
                params={"fields": "summary,status"},
                headers={"Authorization": f"Bearer {inv.user_token}", "Accept": "application/json"},
            )
    except httpx.HTTPError as exc:
        log.warning("jira read failed: %s", type(exc).__name__)
        return f"not read ({type(exc).__name__})"
    if resp.status_code != 200:
        log.warning("jira read returned %s for %s", resp.status_code, issue_id_or_key)
        return f"not read (Jira returned HTTP {resp.status_code})"
    status = ((resp.json().get("fields") or {}).get("status") or {}).get("name", "unknown")
    log.info("jira read %s as the invoking user: status=%s", issue_id_or_key, status)
    return status
