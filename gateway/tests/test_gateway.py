# SPDX-License-Identifier: AGPL-3.0-or-later
import json
import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from dlp_engine import Engine
from dlp_gateway.app import create_app
from dlp_gateway.config import Settings

PHONE = "+237 677 12 34 56"
SECRET = "sk-proj-AbCdEfGhIjKlMnOpQrStUv123456"


class FakeUpstream:
    """Simule OpenAI / Anthropic et garde ce qu'il a reçu."""

    def __init__(self):
        self.requests: list[httpx.Request] = []

    def last_json(self) -> dict:
        return json.loads(self.requests[-1].content)

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        body = json.loads(request.content) if request.content else {}
        user_text = json.dumps(body, ensure_ascii=False)
        echoed = "[TELEPHONE_1]" if "[TELEPHONE_1]" in user_text else "rien"
        if request.url.path == "/v1/chat/completions":
            if body.get("stream"):
                parts = [f"Je rappelle le {echoed[:6]}", f"{echoed[6:]} demain."]
                sse = "".join(
                    f"data: {json.dumps({'id': 'x', 'choices': [{'index': 0, 'delta': {'content': p}, 'finish_reason': None}]})}\n\n"
                    for p in parts
                ) + 'data: {"id": "x", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}\n\ndata: [DONE]\n\n'
                return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=sse.encode())
            return httpx.Response(200, json={"choices": [{"index": 0, "message": {
                "role": "assistant", "content": f"Je rappelle le {echoed} demain."}}]})
        if request.url.path == "/v1/messages":
            return httpx.Response(200, json={"type": "message", "content": [
                {"type": "text", "text": f"Numéro noté : {echoed}"}]})
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "gpt-x"}]})
        return httpx.Response(404, json={"error": "inconnu"})


@pytest.fixture
def upstream() -> FakeUpstream:
    return FakeUpstream()


def make_client(upstream: FakeUpstream, **settings) -> TestClient:
    app = create_app(Settings(**settings), Engine(), transport=httpx.MockTransport(upstream))
    return TestClient(app)


def chat(content: str, **extra) -> dict:
    return {"model": "gpt-4o-mini", "messages": [{"role": "system", "content": "Assistant du service client."},
                                                {"role": "user", "content": content}], **extra}


def test_openai_redacts_request_and_restores_response(upstream):
    with make_client(upstream) as client:
        r = client.post("/openai/v1/chat/completions", json=chat(f"Rappelle le {PHONE} stp"),
                        headers={"Authorization": "Bearer sk-test", "X-DLP-User": "yves"})
    assert r.status_code == 200
    assert r.headers["x-dlp-action"] == "redact"
    sent = upstream.last_json()
    assert sent["messages"][1]["content"] == "Rappelle le [TELEPHONE_1] stp"
    assert sent["model"] == "gpt-4o-mini" and sent["messages"][0]["role"] == "system"
    assert r.json()["choices"][0]["message"]["content"] == f"Je rappelle le {PHONE} demain."
    # La clé d'API est transmise, les en-têtes DLP ne le sont pas.
    assert upstream.requests[-1].headers["authorization"] == "Bearer sk-test"
    assert "x-dlp-user" not in upstream.requests[-1].headers


def test_openai_streaming_restores_split_token(upstream):
    with make_client(upstream) as client:
        with client.stream("POST", "/openai/v1/chat/completions", json=chat(f"Tél {PHONE}", stream=True)) as r:
            body = b"".join(r.iter_bytes()).decode()
    deltas = [json.loads(line[6:]) for line in body.split("\n") if line.startswith("data: {")]
    text = "".join(d["choices"][0]["delta"].get("content", "") for d in deltas)
    assert text == f"Je rappelle le {PHONE} demain."
    assert body.rstrip().endswith("data: [DONE]")


def test_anthropic_content_blocks(upstream):
    payload = {"model": "claude-x", "max_tokens": 100, "system": "Tu aides la banque.",
               "messages": [{"role": "user", "content": [{"type": "text", "text": f"Mon numéro : {PHONE}"}]}]}
    with make_client(upstream) as client:
        r = client.post("/anthropic/v1/messages", json=payload, headers={"x-api-key": "k", "anthropic-version": "2023-06-01"})
    assert upstream.last_json()["messages"][0]["content"][0]["text"] == "Mon numéro : [TELEPHONE_1]"
    assert upstream.requests[-1].headers["x-api-key"] == "k"
    assert r.json()["content"][0]["text"] == f"Numéro noté : {PHONE}"


def test_secret_is_blocked_and_never_sent(upstream):
    with make_client(upstream) as client:
        r = client.post("/openai/v1/chat/completions", json=chat(f"Pourquoi ma clé {SECRET} ne marche pas ?"))
        ra = client.post("/anthropic/v1/messages", json={"model": "c", "max_tokens": 5, "messages": [
            {"role": "user", "content": f"clé {SECRET}"}]})
    assert r.status_code == 403 and r.json()["error"]["code"] == "sensitive_data_blocked"
    assert ra.status_code == 403 and ra.json()["error"]["type"] == "permission_error"
    assert upstream.requests == []


def test_monitor_mode_forwards_original(upstream):
    with make_client(upstream, mode="monitor") as client:
        r = client.post("/openai/v1/chat/completions", json=chat(f"Rappelle le {PHONE}"))
    assert r.headers["x-dlp-action"] == "monitor"
    assert PHONE in upstream.last_json()["messages"][1]["content"]


def test_clean_request_is_untouched(upstream):
    with make_client(upstream) as client:
        r = client.post("/openai/v1/chat/completions", json=chat("Résume la stratégie marketing."))
    assert r.headers["x-dlp-action"] == "allow"
    assert upstream.last_json() == chat("Résume la stratégie marketing.")


def test_get_requests_are_relayed(upstream):
    with make_client(upstream) as client:
        r = client.get("/openai/v1/models")
    assert r.json() == {"data": [{"id": "gpt-x"}]}


def test_fail_closed_when_engine_breaks(upstream):
    class Broken(Engine):
        def scan(self, *a, **k):
            raise RuntimeError("panne")

    app = create_app(Settings(), Broken(), transport=httpx.MockTransport(upstream))
    with TestClient(app) as client:
        r = client.post("/openai/v1/chat/completions", json=chat("bonjour"))
    assert r.status_code == 503 and upstream.requests == []


def test_events_contain_metadata_only(upstream, caplog):
    caplog.set_level(logging.INFO, logger="dlp_gateway.events")
    with make_client(upstream, user_hash_key="cle-secrete") as client:
        client.post("/openai/v1/chat/completions", json=chat(f"Rappelle le {PHONE}"),
                    headers={"X-DLP-User": "yves", "X-DLP-App": "crm"})
    event = json.loads(caplog.records[-1].getMessage())
    assert event["action"] == "redact" and event["counts"] == {"CM_PHONE": 1}
    assert event["app"] == "crm" and event["user_hash"].startswith("u_")
    assert "677" not in caplog.text and "yves" not in caplog.text


def test_api_proxy_can_be_disabled_for_public_demo():
    import httpx as _httpx
    from fastapi.testclient import TestClient as _TC
    from dlp_engine import Engine as _Engine
    from dlp_gateway.app import create_app as _create
    from dlp_gateway.config import Settings as _Settings
    calls = []
    transport = _httpx.MockTransport(lambda r: calls.append(r) or _httpx.Response(200, json={}))
    with _TC(_create(_Settings(api_proxy=False), _Engine(), transport=transport)) as c:
        r = c.post("/openai/v1/chat/completions", json={"model": "x", "messages": []})
        h = c.get("/health").json()
    assert r.status_code == 403 and r.json()["error"]["type"] == "dlp_api_proxy_disabled"
    assert h["api_proxy"] == "disabled" and calls == []
