# SPDX-License-Identifier: AGPL-3.0-or-later
"""Génère des événements de démonstration réalistes pour essayer la console.

Usage :
    python -m dlp_admin.demo --out deploy/local/.run/logs/events.jsonl --days 14

Les événements ont exactement le format de la passerelle. Ils sont fictifs (applications,
utilisateurs pseudonymisés, volumes) et marqués "demo": true. --append ajoute au fichier
au lieu de le remplacer.
"""

from __future__ import annotations

import argparse
import json
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

APPS = {"crm": 5, "support-client": 4, "ranya": 3, "rh-portail": 2, "outils-dev": 2}
PROVIDERS = {"openai": 6, "anthropic": 4}
# Types détectés par application : (type, poids)
APP_TYPES = {
    "crm": [("CM_PHONE", 5), ("EMAIL", 4), ("AMOUNT", 3), ("CM_RIB", 2), ("IBAN", 1), ("CARD_NUMBER", 1)],
    "support-client": [("CM_PHONE", 6), ("EMAIL", 3), ("AMOUNT", 2), ("CARD_NUMBER", 1), ("CM_CNI", 1)],
    "ranya": [("AMOUNT", 5), ("CM_PHONE", 2), ("CM_NIU", 1)],
    "rh-portail": [("CM_CNI", 3), ("AMOUNT", 3), ("EMAIL", 2), ("CM_PHONE", 2), ("CM_RIB", 1)],
    "outils-dev": [("SECRET", 4), ("EMAIL", 1)],
}
BLOCK_TYPES = {"SECRET", "CARD_NUMBER"}


def _weighted(rng: random.Random, table: dict[str, int]) -> str:
    return rng.choices(list(table), weights=list(table.values()))[0]


def _hourly_weight(hour_local: int, weekday: int) -> float:
    if weekday >= 5:
        return 0.15
    if 8 <= hour_local < 12:
        return 1.0
    if 12 <= hour_local < 14:
        return 0.5
    if 14 <= hour_local < 18:
        return 0.85
    if 18 <= hour_local < 21:
        return 0.2
    return 0.03


def generate(days: int, per_peak_hour: int, seed: int, tz_hours: int = 1) -> list[dict]:
    rng = random.Random(seed)
    users = [f"u_{rng.getrandbits(64):016x}" for _ in range(40)]
    heavy = users[:4]  # quelques utilisateurs qui envoient beaucoup de données sensibles
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    events = []
    for h in range(days * 24, 0, -1):
        hour_start = now - timedelta(hours=h)
        local = hour_start + timedelta(hours=tz_hours)
        # Légère hausse de l'activité au fil des jours (adoption de l'IA).
        trend = 0.7 + 0.6 * (1 - h / (days * 24))
        expected = per_peak_hour * _hourly_weight(local.hour, local.weekday()) * trend
        count = max(0, round(rng.gauss(expected, expected ** 0.5)))
        for _ in range(count):
            app = _weighted(rng, APPS)
            user = rng.choice(heavy) if rng.random() < 0.2 else rng.choice(users)
            sensitive_rate = 0.55 if user in heavy else 0.22
            types: dict[str, int] = {}
            if rng.random() < sensitive_rate:
                pool = APP_TYPES[app]
                for _ in range(rng.choice([1, 1, 1, 2, 2, 3])):
                    t = rng.choices([p[0] for p in pool], weights=[p[1] for p in pool])[0]
                    types[t] = types.get(t, 0) + rng.choice([1, 1, 1, 2])
            blocked = sorted(set(types) & BLOCK_TYPES)
            action = "block" if blocked else ("redact" if types else "allow")
            ts = hour_start + timedelta(seconds=rng.randint(0, 3599))
            events.append({
                "event_id": f"evt_{uuid.UUID(int=rng.getrandbits(128)).hex[:20]}",
                "timestamp": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "channel": "api",
                "provider": _weighted(rng, PROVIDERS),
                "path": "chat/completions",
                "app": app,
                "user_hash": user,
                "action": action,
                "finding_types": sorted(types),
                "counts": types,
                "blocked_types": blocked,
                "max_score": round(rng.uniform(0.75, 1.0), 3) if types else 0.0,
                "inspection_latency_ms": round(rng.lognormvariate(-0.6, 0.45) + (8 if rng.random() < 0.01 else 0), 2),
                "demo": True,
            })
    events.sort(key=lambda e: e["timestamp"])
    return events


def heartbeats(seed: int, devices: int = 24, silent: int = 3) -> list[dict]:
    """Derniers signaux de présence fictifs : la plupart récents, quelques postes silencieux."""
    rng = random.Random(seed + 1)
    now = datetime.now(timezone.utc)
    out = []
    for i in range(devices):
        minutes = rng.randint(90, 600) if i < silent else rng.randint(0, 4)
        out.append({
            "event_type": "heartbeat", "timestamp": (now - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "channel": "browser", "device_id": str(uuid.UUID(int=rng.getrandbits(128))),
            "extension_version": "0.2.0", "managed": i % 6 != 0, "user_hash": f"u_{rng.getrandbits(64):016x}",
            "demo": True,
        })
    return out


# Journal de proxy fictif (format Squid) pour la section « Outils d'IA repérés ».
DEMO_TRAFFIC = {"chatgpt.com": 60, "claude.ai": 18, "gemini.google.com": 14, "chat.deepseek.com": 9,
                "api.openai.com": 6, "www.deepl.com": 12, "meta.ai": 4, "api.githubcopilot.com": 5,
                "copilot.microsoft.com": 8, "assistant-gpt.example.net": 2, "www.example.cm": 40}


def proxy_log(seed: int, lines: int = 1500) -> list[str]:
    rng = random.Random(seed + 2)
    now = datetime.now(timezone.utc).timestamp()
    clients = [f"10.12.{rng.randint(0, 3)}.{rng.randint(10, 250)}" for _ in range(60)]
    out = []
    for _ in range(lines):
        host = _weighted(rng, DEMO_TRAFFIC)
        ts = now - rng.uniform(0, 7 * 86400)
        out.append(f"{ts:.3f} {rng.randint(40, 900):6d} {rng.choice(clients)} TCP_TUNNEL/200 {rng.randint(500, 90000)} "
                   f"CONNECT {host}:443 - HIER_DIRECT/203.0.113.{rng.randint(1, 254)} -")
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--per-peak-hour", type=int, default=40, help="requêtes par heure de pointe")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--append", action="store_true")
    args = parser.parse_args(argv)

    events = generate(args.days, args.per_peak_hour, args.seed) + heartbeats(args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("a" if args.append else "w", encoding="utf-8") as fh:
        for e in events:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    print(f"{len(events)} événements de démonstration écrits dans {args.out}")

    # Repérage des outils d'IA sur un journal de proxy fictif.
    from .discovery import analyze
    report = analyze(proxy_log(args.seed))
    report["sources"] = ["journal de proxy fictif (démonstration)"]
    report["demo"] = True
    discovery = args.out.with_name("discovery.json")
    discovery.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Repérage fictif des outils d'IA écrit dans {discovery}")


if __name__ == "__main__":
    main()
