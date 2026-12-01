# SPDX-License-Identifier: AGPL-3.0-or-later
from fastapi.testclient import TestClient

from dlp_engine.api.main import create_app
from dlp_engine.pipeline import Engine

client = TestClient(create_app(Engine()))


def test_health():
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["layers"] == [1]


def test_scan_returns_findings_without_raw_values():
    payload = {
        "content": "Tél : +237 677 12 34 56, email a.ngono@exemple.cm",
        "context": {"app": "chatgpt.com", "account": "personal", "channel": "browser"},
        "options": {"return_redacted": True},
    }
    body = client.post("/v1/scan", json=payload).json()
    assert [f["type"] for f in body["findings"]] == ["CM_PHONE", "EMAIL"]
    assert body["max_severity"] == "high"
    assert body["redacted"] == "Tél : [TELEPHONE_1], email [EMAIL_1]"
    # La réponse de /v1/scan ne renvoie jamais les valeurs détectées.
    assert "677" not in str(body["findings"])


def test_redact_then_restore_roundtrip():
    text = "Envoie 75 000 FCFA au 699123456"
    red = client.post("/v1/redact", json={"content": text}).json()
    assert red["redacted"] == "Envoie [MONTANT_1] au [TELEPHONE_1]"
    answer = "C'est noté : [MONTANT_1] vers [TELEPHONE_1]."
    restored = client.post("/v1/restore", json={"content": answer, "mapping": red["mapping"]}).json()
    assert restored["restored"] == "C'est noté : 75 000 FCFA vers 699123456."


def test_validation_error_on_missing_content():
    assert client.post("/v1/scan", json={}).status_code == 422
