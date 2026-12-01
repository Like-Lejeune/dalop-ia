# SPDX-License-Identifier: AGPL-3.0-or-later
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from dlp_admin.analytics import Filters, recent, summarize
from dlp_admin.app import create_app
from dlp_admin.demo import generate
from dlp_admin.store import EventStore

NOW = datetime(2026, 11, 26, 10, 30, tzinfo=timezone.utc)


def event(hours_ago: float, action="allow", app="crm", types=None, provider="openai", user="u_1") -> dict:
    ts = NOW - timedelta(hours=hours_ago)
    counts = {t: 1 for t in (types or [])}
    return {"timestamp": ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "provider": provider, "app": app, "user_hash": user,
            "action": action, "finding_types": sorted(counts), "counts": counts, "inspection_latency_ms": 0.5}


def write(path, events):
    path.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")


def test_store_reads_incrementally_and_survives_truncation(tmp_path):
    f = tmp_path / "events.jsonl"
    write(f, [event(1), event(2)])
    store = EventStore(f)
    assert len(store.events()) == 2
    with f.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event(0.5)) + "\n")
        fh.write('{"incomplet": ')  # ligne en cours d'écriture : ignorée pour l'instant
    assert len(store.events()) == 3
    write(f, [event(1)])  # fichier vidé et réécrit (nouveau déploiement)
    assert len(store.events()) == 1


def test_store_counts_invalid_lines(tmp_path):
    f = tmp_path / "events.jsonl"
    f.write_text('pas du json\n{"timestamp": "mauvais"}\n' + json.dumps(event(1)) + "\n", encoding="utf-8")
    store = EventStore(f)
    assert len(store.events()) == 1 and store.invalid_lines == 2


def test_missing_file_gives_empty_store(tmp_path):
    assert EventStore(tmp_path / "absent.jsonl").events() == []


def load(tmp_path, events):
    f = tmp_path / "e.jsonl"
    write(f, events)
    return EventStore(f).events()


def test_kpis_and_filters(tmp_path):
    events = load(tmp_path, [
        event(1, "block", types=["SECRET"], app="outils-dev"),
        event(2, "redact", types=["CM_PHONE", "EMAIL"]),
        event(3, "allow"),
        event(30, "redact", types=["AMOUNT"], provider="anthropic"),  # hors 24 h
        event(24 * 10, "allow"),                                      # hors 7 jours
    ])
    s = summarize(events, Filters(period="24h"), now=NOW)
    assert s["kpis"]["total"] == 3 and s["kpis"]["block"] == 1 and s["kpis"]["redact"] == 1
    assert s["kpis"]["sensitive_rate"] == pytest.approx(2 / 3, abs=1e-3)
    assert s["window"]["granularity"] == "hour" and len(s["timeline"]["points"]) == 24
    assert sum(p.get("block", 0) for p in s["timeline"]["points"]) == 1

    week = summarize(events, Filters(period="7d"), now=NOW)
    assert week["kpis"]["total"] == 4 and len(week["timeline"]["points"]) == 7
    assert week["options"]["providers"] == ["anthropic", "openai"]

    only_crm = summarize(events, Filters(period="7d", app="crm"), now=NOW)
    assert only_crm["kpis"]["total"] == 3
    assert {t["type"] for t in only_crm["types"]} == {"CM_PHONE", "EMAIL", "AMOUNT"}
    # Les listes de filtres restent complètes même quand une application est choisie.
    assert only_crm["options"]["apps"] == ["crm", "outils-dev"]


def test_daily_buckets_follow_browser_timezone(tmp_path):
    # 23 h 30 UTC = 0 h 30 le lendemain à Douala (UTC+1)
    events = load(tmp_path, [event(11, "allow")])  # 2026-11-25T23:30Z
    utc = summarize(events, Filters(period="7d"), now=NOW)["timeline"]["points"]
    local = summarize(events, Filters(period="7d", tz_minutes=60), now=NOW)["timeline"]["points"]
    assert next(p["start"] for p in utc if p.get("allow")) == "2026-11-25T00:00"
    assert next(p["start"] for p in local if p.get("allow")) == "2026-11-26T00:00"


def test_users_ranked_by_blocks_and_recent_events(tmp_path):
    events = load(tmp_path, [
        event(1, "redact", types=["EMAIL"], user="u_a"),
        event(2, "redact", types=["EMAIL"], user="u_a"),
        event(3, "block", types=["SECRET"], user="u_b"),
    ])
    s = summarize(events, Filters(period="24h"), now=NOW)
    assert [u["user"] for u in s["users"]] == ["u_b", "u_a"]
    rows = recent(events, Filters(period="24h"), limit=2, now=NOW)
    assert [r["action"] for r in rows] == ["redact", "redact"] and rows[0]["types"] == ["E-mail"]


def test_demo_generator_is_realistic():
    events = generate(days=7, per_peak_hour=30, seed=1)
    actions = {e["action"] for e in events}
    assert actions == {"allow", "redact", "block"}
    assert all(e["action"] == "block" for e in events if {"SECRET", "CARD_NUMBER"} & set(e["finding_types"]))
    assert events == sorted(events, key=lambda e: e["timestamp"])


@pytest.fixture
def client(tmp_path):
    f = tmp_path / "events.jsonl"
    e = event(0, "block", types=["SECRET"])
    # L'API compare à l'heure réelle : événement daté d'il y a une heure.
    e["timestamp"] = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    write(f, [e])
    return TestClient(create_app(events_file=str(f), user="admin", password="secret-test"))


def test_auth_required_everywhere_except_health(client):
    assert client.get("/health").status_code == 200
    for path in ("/", "/static/app.js", "/api/summary", "/api/events"):
        assert client.get(path).status_code == 401, path
    assert client.get("/api/summary", auth=("admin", "mauvais")).status_code == 401


def test_api_and_static_with_auth(client):
    auth = ("admin", "secret-test")
    r = client.get("/", auth=auth)
    assert r.status_code == 200 and "DaLoP IA" in r.text
    assert "Content-Security-Policy" in r.headers
    assert client.get("/static/app.js", auth=auth).status_code == 200
    assert client.get("/static/../app.py", auth=auth).status_code == 404
    summary = client.get("/api/summary?period=24h", auth=auth).json()
    assert summary["kpis"]["block"] == 1 and summary["source"]["exists"]
    assert client.get("/api/summary?period=1an", auth=auth).status_code == 422
    assert client.get("/api/events?limit=5", auth=auth).json()[0]["action"] == "block"


def test_refuses_to_start_without_password(tmp_path):
    with pytest.raises(RuntimeError, match="mot de passe"):
        create_app(events_file=str(tmp_path / "e.jsonl"), password="")


def beat(minutes_ago: float, device="poste-0001", managed=True) -> dict:
    ts = NOW - timedelta(minutes=minutes_ago)
    return {"event_type": "heartbeat", "timestamp": ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "channel": "browser",
            "device_id": device, "extension_version": "0.2.0", "managed": managed, "user_hash": "u_9"}


def test_heartbeats_are_kept_apart_and_silent_devices_flagged(tmp_path):
    from dlp_admin.analytics import devices_report
    f = tmp_path / "events.jsonl"
    write(f, [event(1), beat(60, "poste-0001"), beat(2, "poste-0001"), beat(40, "poste-0002", managed=False)])
    store = EventStore(f)
    assert len(store.events()) == 1  # les signaux ne comptent pas comme des requêtes
    report = devices_report(store.devices(), 15, now=NOW)
    assert report["total"] == 2 and report["active"] == 1 and report["silent"] == 1 and report["managed"] == 1
    assert report["devices"][0]["device_id"] == "poste-0002" and report["devices"][0]["silent"] is True


def test_devices_api_requires_auth(tmp_path):
    f = tmp_path / "events.jsonl"
    write(f, [beat(1)])
    with TestClient(create_app(str(f), "admin", "secret")) as c:
        assert c.get("/api/devices").status_code == 401
        body = c.get("/api/devices", auth=("admin", "secret")).json()
    assert body["total"] == 1
