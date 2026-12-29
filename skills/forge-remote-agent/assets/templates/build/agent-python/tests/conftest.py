"""Build stage: keep the base protocol tests (test_agent.py) meaningful after the stub was replaced.

They exercise the A2A contract, not the model, so for that module the site counts as configured and the
model echoes what Jira sent. test_build.py fakes things itself.
"""
import asyncio

import pytest

from app import llm


@pytest.fixture(autouse=True)
def echo_model_for_protocol_tests(request, monkeypatch):
    if request.module.__name__ != "test_agent":
        return

    async def chat(cfg, messages, tools=None, timeout=90):
        await asyncio.sleep(0.05)
        return {"role": "assistant", "content": "\n".join(m["content"] for m in messages if m["role"] == "user")}

    async def no_comment(inv, key, text):
        return "0"

    monkeypatch.setattr("app.config_api.llm_config_for",
                        lambda settings, cloud_id: llm.LlmConfig(base_url="https://llm.invalid/v1", model="echo", api_key="test"))
    monkeypatch.setattr("app.llm.chat", chat)
    monkeypatch.setattr("app.jira_tools.add_comment_as_agent", no_comment)
