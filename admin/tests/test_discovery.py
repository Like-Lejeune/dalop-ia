# SPDX-License-Identifier: AGPL-3.0-or-later
import json

from dlp_admin.discovery import Matcher, analyze, load_catalogue, main, parse_line

SQUID = ("1764525600.123    245 10.0.0.15 TCP_TUNNEL/200 5120 CONNECT chatgpt.com:443 - HIER_DIRECT/104.18.32.47 -\n"
         "1764525601.456    120 10.0.0.16 TCP_TUNNEL/200 3011 CONNECT api.anthropic.com:443 jdupont HIER_DIRECT/1.2.3.4 -\n"
         "1764525602.789     80 10.0.0.15 TCP_MISS/200 900 GET http://www.example.cm/index.html - HIER_DIRECT/5.6.7.8 text/html\n")
WINDNS = ("11/30/2026 7:03:45 PM 0E2C PACKET  000001D2 UDP Rcv 10.0.0.17   8b1c   Q [0001   D   NOERROR] A      "
          "(4)chat(8)deepseek(3)com(0)\n"
          "11/30/2026 7:03:46 PM 0E2C PACKET  000001D2 UDP Rcv 10.0.0.18   8b1d   Q [0001   D   NOERROR] A      "
          "(3)www(6)claude(2)ai(0)\n")
GENERIC = ("2026-11-30T19:04:00Z,10.0.0.19,query,gemini.google.com,A\n"
           "Nov 30 19:05:01 fw1 unbound: info: 10.0.0.20 mon-assistant-gpt.example.com. A IN\n")


def test_catalogue_is_consistent():
    services = load_catalogue()
    domains = [d for s in services for d in s.domains]
    assert len(domains) == len(set(domains)), "un domaine appartient à deux services"
    assert {s.id for s in services if s.covered} >= {"chatgpt", "claude", "gemini"}


def test_matcher_handles_subdomains():
    m = Matcher(load_catalogue())
    assert m.match("www.claude.ai").id == "claude"
    assert m.match("api.openai.com").id == "openai-api"
    assert m.match("notclaude.ai") is None


def test_parsers():
    assert [(h.domain, h.client, h.user) for h in parse_line(SQUID.splitlines()[1])] == \
        [("api.anthropic.com", "10.0.0.16", "jdupont")]
    assert [(h.domain, h.client) for h in parse_line(WINDNS.splitlines()[0])] == [("chat.deepseek.com", "10.0.0.17")]


def test_analyze_mixed_logs():
    report = analyze((SQUID + WINDNS + GENERIC).splitlines(), key="cle")
    names = {r["id"]: r for r in report["services"]}
    assert set(names) == {"chatgpt", "anthropic-api", "deepseek", "claude", "gemini"}
    assert names["anthropic-api"]["covered"] is False and report["uncovered"] == 1
    assert report["clients_using_ai"] == 5
    assert report["services"][0]["id"] == "anthropic-api"  # les non couverts d'abord
    assert report["to_review"] == [{"domain": "mon-assistant-gpt.example.com", "requests": 1}]
    assert "10.0.0" not in json.dumps(report)  # postes pseudonymisés


def test_cli_writes_report(tmp_path, capsys):
    log = tmp_path / "access.log"
    log.write_text(SQUID, encoding="utf-8")
    out = tmp_path / "discovery.json"
    assert main([str(log), "--out", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["sources"] == ["access.log"] and len(data["services"]) == 2
    assert main([str(tmp_path / "absent.log")]) == 1


def test_console_shows_discovery(tmp_path):
    from fastapi.testclient import TestClient
    from dlp_admin.app import create_app
    events = tmp_path / "events.jsonl"
    events.write_text("", encoding="utf-8")
    with TestClient(create_app(str(events), "admin", "secret")) as c:
        assert c.get("/api/discovery", auth=("admin", "secret")).json()["available"] is False
        log = tmp_path / "access.log"
        log.write_text(SQUID, encoding="utf-8")
        main([str(log), "--out", str(tmp_path / "discovery.json")])
        body = c.get("/api/discovery", auth=("admin", "secret")).json()
    assert body["available"] is True and body["services"][0]["name"] == "API Anthropic"
