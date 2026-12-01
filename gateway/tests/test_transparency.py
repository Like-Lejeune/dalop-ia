# SPDX-License-Identifier: AGPL-3.0-or-later
import httpx
from fastapi.testclient import TestClient

from dlp_engine import Engine
from dlp_gateway.app import create_app
from dlp_gateway.config import Settings


def client(**settings) -> TestClient:
    return TestClient(create_app(Settings(**settings), Engine(),
                                 transport=httpx.MockTransport(lambda r: httpx.Response(500))))


def test_transparency_json_reflects_real_configuration():
    with client(org_name="ACE FINANCE", privacy_contact="dpo@example.cm") as c:
        data = c.get("/dlp/v1/transparency").json()
    assert data["product"] == "DaLoP IA" and data["organization"] == "ACE FINANCE"
    assert data["browser_mode"] == "mask" and data["browser_mode_label"] == "Masquage"
    assert {p["id"] for p in data["packs"]} >= {"cemac-finance", "cameroun-identite", "secrets-techniques"}
    labels = [t["label"] for t in data["protected_types"]]
    assert "RIB" in labels and "Téléphone" in labels
    assert data["protected_types"][0]["severity"] == "critical"  # les plus graves en premier
    assert any("texte de vos messages" in x for x in data["never_recorded"])
    assert "claude.ai" in data["monitored_sites"]


def test_transparency_page_is_static_html_with_strict_csp():
    with client(browser_mode="observe", org_name="<script>x</script>") as c:
        r = c.get("/transparence")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert "Observation" in r.text and "Ce qui n'est jamais enregistré" in r.text
    assert "<script>" not in r.text and "&lt;script&gt;" in r.text  # nom échappé, aucun script


def test_sites_match_extension_manifest():
    import json
    from pathlib import Path
    from dlp_gateway.transparency import MONITORED_SITES
    manifest = json.loads((Path(__file__).resolve().parents[2] / "extension" / "manifest.json").read_text(encoding="utf-8"))
    hosts = {m.split("/")[2].removeprefix("www.") for m in manifest["content_scripts"][0]["matches"]}
    hosts -= {"127.0.0.1", "localhost"}
    assert hosts == set(MONITORED_SITES)


def test_transparency_shows_active_signed_bundle(tmp_path, monkeypatch):
    (tmp_path / "actif.json").write_text('{"nom": "banque-cemac", "version": "2026.12.0"}', encoding="utf-8")
    monkeypatch.setenv("DLP_PAQUETS_DIR", str(tmp_path))
    with client() as c:
        data = c.get("/dlp/v1/transparency").json()
        page = c.get("/transparence").text
    assert data["signed_bundle"] == {"nom": "banque-cemac", "version": "2026.12.0"}
    assert "banque-cemac 2026.12.0" in page
