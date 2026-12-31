"""Build stage: configuration lifecycle and the LLM tool loop, with the model, Jira and the state API faked."""
import asyncio
import json

import pytest
from starlette.testclient import TestClient

from app import config_api, jira_tools
from app.main import create_app
from test_agent import RPC, assignment, poll, read_sse, rpc, settings, signer  # noqa: F401  (signer is a fixture)

CONFIG = "/atlassian/config"


@pytest.fixture
def fakes(monkeypatch):
    calls = {"reports": [], "comments": [], "reads": [], "llm": 0}

    async def check(cfg):
        return (cfg.api_key != "bad"), ("ok" if cfg.api_key != "bad" else "HTTP 401")

    async def report(inv, module_key, state):
        calls["reports"].append((module_key, state, inv.cloud_id))
        return True, "HTTP 204"

    async def chat(cfg, messages, tools=None, timeout=90):
        await asyncio.sleep(0.05)  # like a real call: lets the stream subscribe before the task finishes
        calls["llm"] += 1
        if calls["llm"] == 1:
            return {"role": "assistant", "content": "Let me read the work item.",
                    "tool_calls": [{"id": "t1", "type": "function",
                                    "function": {"name": "get_work_item", "arguments": json.dumps({"key": "AW-1"})}}]}
        assert any(m.get("role") == "tool" for m in messages)
        return {"role": "assistant", "content": "Summary: checkout fails.\n\n- Reproduce\n- Fix"}

    async def get_work_item(inv, key):
        calls["reads"].append(key)
        return {"key": key, "summary": "Checkout", "description": "Fix the checkout bug"}

    async def add_comment(inv, key, text):
        calls["comments"].append((key, text))
        return "10001"

    monkeypatch.setattr("app.llm.check", check)
    monkeypatch.setattr("app.config_state.report", report)
    monkeypatch.setattr("app.llm.chat", chat)
    monkeypatch.setattr("app.jira_tools.get_work_item", get_work_item)
    monkeypatch.setattr("app.jira_tools.add_comment_as_agent", add_comment)
    monkeypatch.setenv("AGENT_MODULE_KEY", "test-agent")
    return calls


def fit_app(tmp_path):
    return create_app(settings(tmp_path, auth_mode="fit", tenant_setup_required=True))


def test_configure_reports_configured_and_hides_key(tmp_path, signer, fakes):
    with TestClient(fit_app(tmp_path)) as c:
        h = {"Authorization": signer(), "x-forge-oauth-system": "sys"}
        assert c.get(CONFIG, headers=h).json()["configured"] is False
        r = c.post(CONFIG, json={"baseUrl": "https://llm.example/v1", "model": "m", "apiKey": "sk-test-12345678"}, headers=h).json()
        assert r["ok"] and r["state"] == "CONFIGURED" and r["configured"]
        assert fakes["reports"] == [("test-agent", "CONFIGURED", "c1")]
        got = c.get(CONFIG, headers=h).json()
        assert got["keyHint"] == "…5678" and "sk-test" not in json.dumps(got)
        assert config_api.llm_config_for(settings(tmp_path), "c1").model == "m"


def test_bad_key_is_rejected_and_nothing_reported(tmp_path, signer, fakes):
    with TestClient(fit_app(tmp_path)) as c:
        h = {"Authorization": signer(), "x-forge-oauth-system": "sys"}
        r = c.post(CONFIG, json={"baseUrl": "https://llm.example/v1", "model": "m", "apiKey": "bad"}, headers=h).json()
        assert r["ok"] is False and "Could not reach the model" in r["message"]
        assert fakes["reports"] == []


def test_config_endpoint_requires_token(tmp_path, fakes):
    with TestClient(fit_app(tmp_path)) as c:
        assert c.get(CONFIG).status_code == 401


def test_unconfigured_site_gets_auth_required(tmp_path, signer, fakes):
    with TestClient(fit_app(tmp_path)) as c:
        t = c.post(RPC, json=rpc("SendMessage", assignment()), headers={"Authorization": signer()}).json()["result"]["task"]
        assert t["status"]["state"] == "TASK_STATE_AUTH_REQUIRED"


def test_configured_site_runs_tool_loop_streams_and_comments(tmp_path, signer, fakes):
    with TestClient(fit_app(tmp_path)) as c:
        h = {"Authorization": signer(), "x-forge-oauth-system": "sys", "x-forge-oauth-user": "usr"}
        c.post(CONFIG, json={"baseUrl": "https://llm.example/v1", "model": "m", "apiKey": "sk-test-12345678"}, headers=h)
        events = read_sse(c, rpc("SendStreamingMessage", assignment()), headers=h)
        texts = [((e.get("result") or {}).get("statusUpdate") or {}).get("status", {}).get("message", {}).get("parts", [{}])[0].get("text", "")
                 for e in events]
        assert any("Reading AW-1" in t for t in texts), texts
        assert any("Thinking" in t for t in texts)
        final = events[-1]["result"]["statusUpdate"]["status"]
        assert final["state"] == "TASK_STATE_COMPLETED"
        assert "Summary: checkout fails" in final["message"]["parts"][0]["text"]
        assert fakes["reads"] == ["AW-1"]
        assert fakes["comments"] and fakes["comments"][0][0] == "AW-1" and "finished this task" in fakes["comments"][0][1]


def test_disconnect_reports_not_configured(tmp_path, signer, fakes):
    with TestClient(fit_app(tmp_path)) as c:
        h = {"Authorization": signer(), "x-forge-oauth-system": "sys"}
        c.post(CONFIG, json={"baseUrl": "https://llm.example/v1", "model": "m", "apiKey": "sk-test-12345678"}, headers=h)
        r = c.delete(CONFIG, headers=h).json()
        assert r["state"] == "NOT_CONFIGURED" and r["configured"] is False
        assert fakes["reports"][-1][1] == "NOT_CONFIGURED"
        t = c.post(RPC, json=rpc("SendMessage", assignment()), headers={"Authorization": signer()}).json()["result"]["task"]
        assert t["status"]["state"] == "TASK_STATE_AUTH_REQUIRED"


def test_markdown_to_adf():
    doc = jira_tools.text_to_adf("Done.\n\n### Next steps\n1. **Review** the `auth` code\n2. Fix\n\n- one\n- two")
    kinds = [n["type"] for n in doc["content"]]
    assert kinds == ["paragraph", "heading", "orderedList", "bulletList"]
    first_item = doc["content"][2]["content"][0]["content"][0]["content"]
    assert first_item[0] == {"type": "text", "text": "Review", "marks": [{"type": "strong"}]}
    assert {"type": "text", "text": "auth", "marks": [{"type": "code"}]} in first_item
    assert "one" in jira_tools.adf_to_text(doc) and "**" not in jira_tools.adf_to_text(doc)


def test_numbering_continues_when_a_list_is_interrupted():
    for text in ("1. a\n\n2. b", "1. a\n   - detail\n2. b"):
        lists = [n for n in jira_tools.text_to_adf(text)["content"] if n["type"] == "orderedList"]
        assert [n.get("attrs", {}).get("order", 1) for n in lists] == [1, 2]


def test_model_call_retries_transient_errors(monkeypatch):
    from app import llm
    attempts = []

    async def flaky(cfg, messages, tools, timeout):
        attempts.append(1)
        if len(attempts) < 3:
            raise llm.LlmError("LLM request failed: ReadTimeout", transient=True)
        return {"role": "assistant", "content": "ok"}

    async def no_sleep(_):
        return None

    monkeypatch.setattr(llm, "_chat_once", flaky)
    monkeypatch.setattr(llm.asyncio, "sleep", no_sleep)
    cfg = llm.LlmConfig(base_url="https://llm.invalid/v1", model="m", api_key="k")
    assert asyncio.run(llm.chat(cfg, [{"role": "user", "content": "hi"}]))["content"] == "ok"
    assert len(attempts) == 3

    attempts.clear()

    async def bad_request(cfg, messages, tools, timeout):
        attempts.append(1)
        raise llm.LlmError("LLM returned HTTP 400", transient=False)

    monkeypatch.setattr(llm, "_chat_once", bad_request)
    with pytest.raises(llm.LlmError):
        asyncio.run(llm.chat(cfg, [{"role": "user", "content": "hi"}]))
    assert len(attempts) == 1
