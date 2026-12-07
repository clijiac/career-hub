"""08-fastapi-agent-service 测试：TestClient + dependency_overrides。"""
import pytest
from fastapi.testclient import TestClient

import service


@pytest.fixture()
def client():
    app = service.create_app()
    with TestClient(app) as c:
        yield c


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert r.json()["ready"] is True            # lifespan 已跑
    assert "service" in r.json() and "model" in r.json()


def test_settings_override():
    app = service.create_app()
    app.dependency_overrides[service.get_settings] = lambda: service.Settings(
        model="fake-9", service_name="test-svc")
    with TestClient(app) as c:
        r = c.get("/healthz")
        assert r.json()["service"] == "test-svc" and r.json()["model"] == "fake-9"


def test_chat_json(client):
    r = client.post("/chat", json={"text": "hi", "session_id": "s1"})
    assert r.status_code == 200
    body = r.json()
    assert body["reply"] == "echo: hi" and body["session_id"] == "s1"


def test_request_id_header(client):
    r = client.post("/chat", json={"text": "x"},
                    headers={"X-Request-Id": "req-123"})
    assert r.headers["X-Request-Id"] == "req-123"
    assert "X-Process-Time-Ms" in r.headers


def test_sse_stream(client):
    r = client.post("/chat/stream", json={"text": "abc"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    lines = r.text.splitlines()
    data_lines = [l for l in lines if l.startswith("data:")]
    assert any("abc" in l for l in data_lines)
    assert "event: done" in lines
    # JSON 编码的负载
    import json as _j
    payloads = [_j.loads(l[5:].strip()) for l in data_lines if l[5:].strip() != "{}"]
    assert any(p.get("token") == "abc" for p in payloads)


def test_dependency_override():
    class FakeAgent:
        def invoke(self, text):
            return "FAKE"
        async def astream(self, text):
            yield "FAKE"
    app = service.create_app()
    app.dependency_overrides[service.get_agent] = lambda: FakeAgent()
    with TestClient(app) as c:
        r = c.post("/chat", json={"text": "x"})
        assert r.json()["reply"] == "FAKE"


def test_agent_error_shape():
    class BoomAgent:
        def invoke(self, text):
            raise RuntimeError("downstream exploded")
        async def astream(self, text):
            yield "x"
    app = service.create_app()
    app.dependency_overrides[service.get_agent] = lambda: BoomAgent()
    with TestClient(app) as c:
        r = c.post("/chat", json={"text": "x"})
        assert r.status_code == 502
        body = r.json()
        assert body["error"]["type"] == "agent_error"
        assert "exploded" in body["error"]["message"]
