# SPDX-License-Identifier: AGPL-3.0-or-later
import json
import logging

import httpx
from fastapi.testclient import TestClient

from dlp_engine import Engine
from dlp_gateway.app import create_app
from dlp_gateway.config import Settings

TOKEN = "jeton-de-test"


def client(**settings) -> TestClient:
    base = {"extension_token": TOKEN, "user_hash_key": "cle"}
    base.update(settings)
    return TestClient(create_app(Settings(**base), Engine(), transport=httpx.MockTransport(lambda r: httpx.Response(500))))


def inspect(c: TestClient, content: str, token: str | None = TOKEN, **extra):
    headers = {"X-DLP-Extension-Token": token} if token else {}
    return c.post("/dlp/v1/browser/inspect", headers=headers,
                  json={"content": content, "site": "chatgpt.com", "user": "yves", **extra})


def test_requires_valid_token():
    with client() as c:
        assert inspect(c, "bonjour", token=None).status_code == 401
        assert inspect(c, "bonjour", token="faux").status_code == 401


def test_disabled_without_configured_token():
    with client(extension_token="") as c:
        assert inspect(c, "bonjour").status_code == 503
        assert c.get("/health").json()["browser"] == "disabled"


def test_observe_mode_reports_without_changing_anything():
    with client(browser_mode="observe") as c:
        body = inspect(c, "Rappelle le +237 699 12 34 56 pour 2 500 000 FCFA, clé AKIAIOSFODNN7EXAMPLE").json()
    assert body["action"] == "monitor" and body["mode"] == "observe"
    assert [f["type"] for f in body["findings"]] == ["SECRET", "CM_PHONE", "AMOUNT"]  # par gravité décroissante
    assert body["findings"][0]["label"] == "Secret technique"
    assert body["max_severity"] == "critical"
    assert body["counts"] == {"CM_PHONE": 1, "AMOUNT": 1, "SECRET": 1}
    # Aucune valeur détectée dans la réponse : seulement types et libellés.
    assert "699" not in json.dumps(body) and "AKIA" not in json.dumps(body)
    assert body["redacted_content"] is None


def test_mask_mode_is_the_default_and_returns_masked_text():
    with client() as c:
        body = inspect(c, "Rappelle le +237 699 12 34 56, clé AKIAIOSFODNN7EXAMPLE").json()
        health = c.get("/health").json()
    assert body["mode"] == "mask" and body["action"] == "redact" and health["browser_mode"] == "mask"
    assert body["redacted_content"] == "Rappelle le [TELEPHONE_1], clé [SECRET_1]"
    assert "699" not in json.dumps(body) and "AKIA" not in json.dumps(body)


def test_mask_mode_leaves_clean_text_alone():
    with client() as c:
        body = inspect(c, "Résume la stratégie marketing 2027").json()
    assert body["action"] == "allow" and body["redacted_content"] is None


def test_invalid_browser_mode_rejected(monkeypatch):
    import pytest
    monkeypatch.setenv("DLP_BROWSER_MODE", "bloquer")
    with pytest.raises(ValueError, match="mask"):
        Settings.from_env()


def test_clean_text_is_allowed():
    with client() as c:
        body = inspect(c, "Résume la stratégie marketing 2027").json()
    assert body["action"] == "allow" and body["findings"] == []


def test_event_written_with_browser_channel_and_no_content(caplog):
    caplog.set_level(logging.INFO, logger="dlp_gateway.events")
    with client() as c:
        inspect(c, "Mon numéro : 699123456", trigger="submit")
    event = json.loads(caplog.records[-1].getMessage())
    assert event["channel"] == "browser" and event["provider"] == "chatgpt.com" and event["app"] == "navigateur"
    assert event["action"] == "redact" and event["counts"] == {"CM_PHONE": 1}
    assert event["user_hash"].startswith("u_") and "yves" not in caplog.text and "699123456" not in caplog.text


def test_connection_test_is_not_logged(caplog):
    caplog.set_level(logging.INFO, logger="dlp_gateway.events")
    with client() as c:
        body = inspect(c, "Test : 699123456", trigger="test").json()
    assert body["findings"][0]["type"] == "CM_PHONE"
    assert not [r for r in caplog.records if r.name == "dlp_gateway.events"]


def test_test_page_served():
    with client() as c:
        r = c.get("/dlp-test/")
    assert r.status_code == 200 and "prompt-textarea" in r.text and "ProseMirror" in r.text


def test_heartbeat_is_logged_without_content(tmp_path, monkeypatch):
    from dlp_gateway import events as ev
    sent = []
    monkeypatch.setattr(ev, "emit", sent.append)
    with client() as c:
        bad = c.post("/dlp/v1/browser/heartbeat", json={"device_id": "abcd1234-ef"})
        ok = c.post("/dlp/v1/browser/heartbeat", headers={"X-DLP-Extension-Token": TOKEN},
                    json={"device_id": "abcd1234-ef", "user": "yves", "extension_version": "0.2.0", "managed": True})
        invalid = c.post("/dlp/v1/browser/heartbeat", headers={"X-DLP-Extension-Token": TOKEN},
                         json={"device_id": "../../etc"})
    assert bad.status_code == 401 and invalid.status_code == 422
    assert ok.json() == {"status": "ok", "mode": "mask", "fail_mode": "open"}
    assert sent[-1]["event_type"] == "heartbeat" and sent[-1]["managed"] is True
    assert sent[-1]["user_hash"] != "yves"


def test_fail_mode_and_cors_for_managed_extension():
    with client(browser_fail_mode="closed") as c:
        health = c.get("/health").json()
        pre = c.options("/dlp/v1/browser/inspect", headers={
            "Origin": "chrome-extension://abcdefghijklmnopabcdefghijklmnop",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-dlp-extension-token"})
        evil = c.options("/dlp/v1/browser/inspect", headers={
            "Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert health["browser_fail_mode"] == "closed"
    assert pre.status_code == 200
    assert pre.headers["access-control-allow-origin"] == "chrome-extension://abcdefghijklmnopabcdefghijklmnop"
    assert "access-control-allow-origin" not in evil.headers


def test_site_profiles_served_with_token_only():
    with client() as c:
        assert c.get("/dlp/v1/browser/sites").status_code == 401
        r = c.get("/dlp/v1/browser/sites", headers={"X-DLP-Extension-Token": TOKEN})
        assert r.status_code == 200
        body = r.json()
        assert body["source"] in ("integre", "paquet")
        assert body["sites"]["claude.ai"]["editeur"]
