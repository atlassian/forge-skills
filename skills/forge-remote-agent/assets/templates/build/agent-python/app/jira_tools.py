"""Jira calls the agent loop uses (build stage).

Reads go out with the invoking user's token (x-forge-oauth-user): the agent sees only what that user can see.
The completion comment goes out with the app system token (x-forge-oauth-system), so Jira attributes it to the
agent, not to the person who assigned the work. Writing comments needs the `write:jira-work` scope.
"""
from __future__ import annotations

import logging
import re

import httpx

from .auth import Invocation

log = logging.getLogger("agent.jira")


class JiraError(Exception):
    pass


def _base(inv: Invocation) -> str:
    if inv.api_base_url:
        return inv.api_base_url.rstrip("/")
    if inv.cloud_id:
        return f"https://api.atlassian.com/ex/jira/{inv.cloud_id}"
    raise JiraError("no Jira site in this request")


async def _call(inv: Invocation, method: str, path: str, token: str | None, **kw) -> dict:
    if not token:
        raise JiraError("no token for this call (expected only in local tests)")
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.request(method, _base(inv) + path, headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json"}, **kw)
    if resp.status_code >= 300:
        raise JiraError(f"Jira {method} {path.split('?')[0]} returned HTTP {resp.status_code}")
    return resp.json() if resp.content else {}


def adf_to_text(node) -> str:
    """Flatten Atlassian Document Format to plain text (enough for an LLM prompt)."""
    if node is None:
        return ""
    if isinstance(node, list):
        return "".join(adf_to_text(n) for n in node)
    if not isinstance(node, dict):
        return str(node)
    kind = node.get("type")
    if kind == "text":
        return node.get("text", "")
    if kind == "mention":
        return (node.get("attrs") or {}).get("text", "@someone")
    if kind == "hardBreak":
        return "\n"
    inner = adf_to_text(node.get("content"))
    if kind in ("paragraph", "heading", "codeBlock", "blockquote"):
        return inner + "\n"
    if kind == "listItem":
        return "- " + inner
    return inner


_INLINE = re.compile(r"\*\*(.+?)\*\*|`([^`]+)`")


def _inline(text: str) -> list[dict]:
    """Text with **bold** and `code` to ADF text nodes."""
    out, pos = [], 0
    for m in _INLINE.finditer(text):
        if m.start() > pos:
            out.append({"type": "text", "text": text[pos:m.start()]})
        if m.group(1) is not None:
            out.append({"type": "text", "text": m.group(1), "marks": [{"type": "strong"}]})
        else:
            out.append({"type": "text", "text": m.group(2), "marks": [{"type": "code"}]})
        pos = m.end()
    if pos < len(text):
        out.append({"type": "text", "text": text[pos:]})
    return out


def text_to_adf(text: str) -> dict:
    """The small Markdown subset models write (headings, - and 1. lists, **bold**, `code`, paragraphs) to ADF."""
    content: list[dict] = []
    para: list[str] = []
    lst: dict | None = None

    def flush_para():
        nonlocal para
        if para:
            nodes = []
            for i, line in enumerate(para):
                if i:
                    nodes.append({"type": "hardBreak"})
                nodes += _inline(line)
            content.append({"type": "paragraph", "content": nodes})
            para = []

    def flush_list():
        nonlocal lst
        if lst:
            content.append(lst)
            lst = None

    for raw in text.strip().splitlines():
        line = raw.rstrip()
        bullet = re.match(r"^\s*[-*]\s+(.*)", line)
        numbered = re.match(r"^\s*(\d+)[.)]\s+(.*)", line)
        heading = re.match(r"^(#{1,6})\s+(.*)", line)
        if not line.strip():
            flush_para(); flush_list()
        elif heading:
            flush_para(); flush_list()
            content.append({"type": "heading", "attrs": {"level": min(len(heading.group(1)) + 1, 6)},
                            "content": _inline(heading.group(2))})
        elif bullet or numbered:
            flush_para()
            kind = "bulletList" if bullet else "orderedList"
            if not lst or lst["type"] != kind:
                flush_list()
                lst = {"type": kind, "content": []}
                if numbered and int(numbered.group(1)) != 1:
                    lst["attrs"] = {"order": int(numbered.group(1))}
            item = bullet.group(1) if bullet else numbered.group(2)
            lst["content"].append({"type": "listItem", "content": [{"type": "paragraph", "content": _inline(item)}]})
        else:
            flush_list()
            para.append(line)
    flush_para(); flush_list()
    return {"type": "doc", "version": 1, "content": content or [{"type": "paragraph", "content": []}]}


async def get_work_item(inv: Invocation, key: str) -> dict:
    data = await _call(inv, "GET", f"/rest/api/3/issue/{key}", inv.user_token,
                       params={"fields": "summary,description,status,issuetype,priority,assignee,reporter,labels,comment"})
    f = data.get("fields") or {}
    comments = ((f.get("comment") or {}).get("comments") or [])[-5:]
    log.info("jira read %s as the invoking user", key)
    return {
        "key": data.get("key", key),
        "summary": f.get("summary"),
        "status": (f.get("status") or {}).get("name"),
        "type": (f.get("issuetype") or {}).get("name"),
        "priority": (f.get("priority") or {}).get("name"),
        "labels": f.get("labels") or [],
        "description": adf_to_text(f.get("description")).strip()[:4000],
        "recent_comments": [{"author": (c.get("author") or {}).get("displayName"),
                             "body": adf_to_text(c.get("body")).strip()[:800]} for c in comments],
    }


async def search_work_items(inv: Invocation, jql: str, limit: int = 5) -> list[dict]:
    data = await _call(inv, "POST", "/rest/api/3/search/jql", inv.user_token,
                       json={"jql": jql, "maxResults": max(1, min(limit, 10)), "fields": ["summary", "status"]})
    log.info("jira search as the invoking user: %d results", len(data.get("issues") or []))
    return [{"key": i.get("key"), "summary": (i.get("fields") or {}).get("summary"),
             "status": ((i.get("fields") or {}).get("status") or {}).get("name")} for i in data.get("issues") or []]


async def add_comment_as_agent(inv: Invocation, key: str, text: str) -> str:
    data = await _call(inv, "POST", f"/rest/api/3/issue/{key}/comment", inv.system_token,
                       json={"body": text_to_adf(text)})
    log.info("jira comment %s on %s as the app", data.get("id"), key)
    return str(data.get("id"))
