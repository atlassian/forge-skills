"""Minimal client for any OpenAI-compatible Chat Completions API with tool calling.

Works with OpenAI, OpenRouter, Azure/AI gateways that expose /chat/completions, and local servers such as
Ollama or vLLM. The admin enters base URL, model and key on the agent's Jira configuration page.
LLM_EXTRA_HEADERS (JSON object, optional) adds headers to every call, e.g. OpenRouter attribution headers.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from dataclasses import dataclass, field

import httpx

log = logging.getLogger("agent.llm")


@dataclass
class LlmConfig:
    base_url: str
    model: str
    api_key: str = field(repr=False)

    @property
    def endpoint(self) -> str:
        return self.base_url.rstrip("/") + "/chat/completions"


class LlmError(Exception):
    def __init__(self, message: str, transient: bool = False):
        super().__init__(message)
        self.transient = transient


def _extra_headers() -> dict:
    raw = os.environ.get("LLM_EXTRA_HEADERS", "").strip()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
        return {str(k): str(v) for k, v in value.items()} if isinstance(value, dict) else {}
    except json.JSONDecodeError:
        log.warning("LLM_EXTRA_HEADERS is not a JSON object; ignored")
        return {}


RETRIES = int(os.environ.get("LLM_RETRIES", "2"))
RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504}


async def chat(cfg: LlmConfig, messages: list[dict], tools: list[dict] | None = None, timeout: float = 45) -> dict:
    """One completion, retried on timeouts and transient HTTP errors (providers sometimes stall mid-body).
    Returns the assistant message dict ({role, content, tool_calls?})."""
    for attempt in range(RETRIES + 1):
        try:
            return await _chat_once(cfg, messages, tools, timeout)
        except LlmError as exc:
            if not exc.transient or attempt == RETRIES:
                raise
            log.warning("llm call failed (%s), retry %d of %d", exc, attempt + 1, RETRIES)
            await asyncio.sleep(1.5 * (attempt + 1))
    raise LlmError("unreachable")


async def _chat_once(cfg: LlmConfig, messages: list[dict], tools: list[dict] | None, timeout: float) -> dict:
    body: dict = {"model": cfg.model, "messages": messages}
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    headers = {"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json", **_extra_headers()}
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(cfg.endpoint, json=body, headers=headers)
    except httpx.HTTPError as exc:
        raise LlmError(f"LLM request failed: {type(exc).__name__}", transient=True) from exc
    if resp.status_code != 200:
        raise LlmError(f"LLM returned HTTP {resp.status_code}: {resp.text[:200]}", transient=resp.status_code in RETRY_STATUS)
    try:
        choice = resp.json()["choices"][0]
    except (ValueError, KeyError, IndexError) as exc:
        raise LlmError("LLM response has no choices") from exc
    usage = resp.json().get("usage") or {}
    log.info("llm call model=%s finish=%s tokens_in=%s tokens_out=%s tool_calls=%s", cfg.model,
             choice.get("finish_reason"), usage.get("prompt_tokens"), usage.get("completion_tokens"),
             len((choice.get("message") or {}).get("tool_calls") or []))
    return choice.get("message") or {}


async def check(cfg: LlmConfig) -> tuple[bool, str]:
    """Cheap connectivity test used when an admin saves the configuration."""
    try:
        # one attempt only: the admin page's invokeRemote call has its own, shorter time limit
        msg = await _chat_once(cfg, [{"role": "user", "content": "Reply with the single word: ok"}], None, 15)
    except LlmError as exc:
        return False, str(exc)
    return True, (msg.get("content") or "").strip()[:40] or "(empty reply)"
