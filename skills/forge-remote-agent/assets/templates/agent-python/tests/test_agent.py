import json
import time
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.testclient import TestClient

from app.config import Settings
from app.main import create_app

APP_ID = "11111111-2222-3333-4444-555555555555"
RPC = "/a2a/json-rpc"


def settings(tmp_path: Path, **overrides) -> Settings:
    base = dict(auth_mode="none", forge_app_id=APP_ID, jwks_url="https://jwks.invalid/keys", port=0,
                data_dir=tmp_path, agent_name="Test Agent", read_work_item=False,
                tenant_setup_required=False, demo_delay_seconds=0.05)
    base.update(overrides)
    return Settings(**base)


def rpc(method, params, req_id="1"):
    return {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}


def assignment(description="Fix the checkout bug", context_id=None):
    msg = {"role": "ROLE_USER", "messageId": "m1", "parts": [
        {"text": "You have been assigned to a work item \"Checkout\"."},
        {"data": {"userAccountId": "u1", "agentAccountId": "a1", "invocationType": "ISSUE_ASSIGNMENT",
                  "issue": {"id": "100", "fields": {"key": "AW-1", "summary": "Checkout", "description": description}}}},
    ]}
    if context_id:
        msg["contextId"] = context_id
    return {"message": msg}


def chat(text, context_id=None):
    msg = {"role": "ROLE_USER", "messageId": "m2", "parts": [{"text": text}]}
    if context_id:
        msg["contextId"] = context_id
    return {"message": msg}


def poll(client, task_id, until, headers=None, timeout=5):
    deadline = time.time() + timeout
    while time.time() < deadline:
        task = client.post(RPC, json=rpc("GetTask", {"id": task_id}), headers=headers or {}).json()["result"]
        if task["status"]["state"] in until:
            return task
        time.sleep(0.02)
    raise AssertionError(f"task {task_id} never reached {until}")


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as c:
        yield c


def test_assignment_returns_working_then_completes(client):
    res = client.post(RPC, json=rpc("SendMessage", assignment())).json()["result"]["task"]
    assert res["status"]["state"] == "TASK_STATE_WORKING"
    assert res["contextId"] and res["id"]
    done = poll(client, res["id"], {"TASK_STATE_COMPLETED"})
    msg = done["status"]["message"]
    assert msg["role"] == "ROLE_AGENT" and msg["taskId"] == res["id"] and msg["contextId"] == res["contextId"]
    assert "AW-1" in msg["parts"][0]["text"]


def test_input_required_then_follow_up_resumes_same_task(client):
    first = client.post(RPC, json=rpc("SendMessage", assignment(description=""))).json()["result"]["task"]
    paused = poll(client, first["id"], {"TASK_STATE_INPUT_REQUIRED"})
    assert "no description" in paused["status"]["message"]["parts"][0]["text"]
    follow = client.post(RPC, json=rpc("SendMessage", chat("Just summarize it", first["contextId"]))).json()["result"]["task"]
    assert follow["id"] == first["id"]
    done = poll(client, first["id"], {"TASK_STATE_COMPLETED"})
    assert "Just summarize it" in done["status"]["message"]["parts"][0]["text"]


def test_new_message_after_terminal_creates_new_task_in_same_context(client):
    first = client.post(RPC, json=rpc("SendMessage", chat("hello"))).json()["result"]["task"]
    poll(client, first["id"], {"TASK_STATE_COMPLETED"})
    second = client.post(RPC, json=rpc("SendMessage", chat("again", first["contextId"]))).json()["result"]["task"]
    assert second["id"] != first["id"] and second["contextId"] == first["contextId"]


def test_cancel_and_cancel_again(client):
    t = client.post(RPC, json=rpc("SendMessage", assignment())).json()["result"]["task"]
    canceled = client.post(RPC, json=rpc("CancelTask", {"id": t["id"]})).json()["result"]
    assert canceled["status"]["state"] == "TASK_STATE_CANCELED"
    err = client.post(RPC, json=rpc("CancelTask", {"id": t["id"]})).json()["error"]
    assert err["code"] == -32002


def test_get_unknown_task_is_task_not_found(client):
    err = client.post(RPC, json=rpc("GetTask", {"id": "nope"})).json()["error"]
    assert err["code"] == -32001
    assert err["data"][0]["reason"] == "TASK_NOT_FOUND"


def test_unknown_method(client):
    assert client.post(RPC, json=rpc("Nope", {})).json()["error"]["code"] == -32601


def read_sse(client, body, headers=None):
    events = []
    with client.stream("POST", RPC, json=body, headers=headers or {}) as r:
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        for line in r.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    return events


def test_streaming_task_first_then_status_until_completed(client):
    events = read_sse(client, rpc("SendStreamingMessage", assignment()))
    results = [e["result"] for e in events]
    assert "task" in results[0]
    assert all("statusUpdate" in r for r in results[1:])
    assert results[-1]["statusUpdate"]["status"]["state"] == "TASK_STATE_COMPLETED"


def test_subscribe_to_terminal_task_is_unsupported(client):
    t = client.post(RPC, json=rpc("SendMessage", chat("hi"))).json()["result"]["task"]
    poll(client, t["id"], {"TASK_STATE_COMPLETED"})
    err = client.post(RPC, json=rpc("SubscribeToTask", {"id": t["id"]})).json()["error"]
    assert err["code"] == -32004


def test_tenant_not_configured_gets_auth_required(tmp_path):
    with TestClient(create_app(settings(tmp_path, tenant_setup_required=True))) as c:
        t = c.post(RPC, json=rpc("SendMessage", assignment())).json()["result"]["task"]
        assert t["status"]["state"] == "TASK_STATE_AUTH_REQUIRED"


@pytest.fixture
def signer(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class FakeKey:
        def __init__(self, k):
            self.key = k

    monkeypatch.setattr("jwt.PyJWKClient.get_signing_key_from_jwt", lambda self, token: FakeKey(key.public_key()))

    def sign(aud=f"ari:cloud:ecosystem::app/{APP_ID}", iss="forge/invocation-token", exp_in=300, installation="inst-1", app_id=APP_ID):
        claims = {"iss": iss, "aud": aud, "iat": int(time.time()), "exp": int(time.time()) + exp_in,
                  "principal": "u1", "app": {"id": f"ari:cloud:ecosystem::app/{app_id}", "installationId": installation, "apiBaseUrl": "https://api.atlassian.com/ex/jira/c1",
                                             "environment": {"type": "DEVELOPMENT"}},
                  "context": {"cloudId": "c1"}}
        return "Bearer " + jwt.encode(claims, key, algorithm="RS256", headers={"kid": "forge/invocation-token/test"})

    return sign


def test_fit_mode_rejects_and_accepts(tmp_path, signer):
    with TestClient(create_app(settings(tmp_path, auth_mode="fit"))) as c:
        body = rpc("SendMessage", chat("hi"))
        assert c.post(RPC, json=body).status_code == 401
        assert c.post(RPC, json=body, headers={"Authorization": signer(aud="ari:cloud:ecosystem::app/other")}).status_code == 401
        assert c.post(RPC, json=body, headers={"Authorization": signer(iss="someone-else")}).status_code == 401
        assert c.post(RPC, json=body, headers={"Authorization": signer(exp_in=-120)}).status_code == 401
        assert c.post(RPC, json=body, headers={"Authorization": signer(app_id="other-app")}).status_code == 401
        ok = c.post(RPC, json=body, headers={"Authorization": signer()})
        assert ok.status_code == 200
        task_id = ok.json()["result"]["task"]["id"]
        same = c.post(RPC, json=rpc("GetTask", {"id": task_id}), headers={"Authorization": signer()}).json()
        assert same["result"]["id"] == task_id
        other = c.post(RPC, json=rpc("GetTask", {"id": task_id}), headers={"Authorization": signer(installation="inst-2")}).json()
        assert other["error"]["code"] == -32001


def test_lifecycle_event_records_installation(tmp_path, signer):
    with TestClient(create_app(settings(tmp_path, auth_mode="fit"))) as c:
        event = {"eventType": "avi:forge:installed:app", "id": "inst-1", "context": "ari:cloud:jira::site/c1",
                 "environment": {"id": "env-1"}, "app": {"version": "1.0.0"}, "installerAccountId": "u1"}
        assert c.post("/atlassian/lifecycle", json=event).status_code == 401
        assert c.post("/atlassian/lifecycle", json=event, headers={"Authorization": signer()}).status_code == 200
    saved = json.loads((tmp_path / "installations.json").read_text())
    assert saved["c1"]["installationId"] == "inst-1"
