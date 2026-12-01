# SPDX-License-Identifier: AGPL-3.0-or-later
"""Agrégats affichés par la console : indicateurs, activité dans le temps, répartitions."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .store import Event

ACTIONS = ("allow", "redact", "block", "monitor")
ACTION_LABELS = {"allow": "Autorisée", "redact": "Masquée", "block": "Bloquée", "monitor": "Surveillée",
                 "fail_open": "Laissée passer (moteur en panne)"}
TYPE_LABELS = {
    "CM_RIB": "RIB CEMAC", "IBAN": "IBAN", "CARD_NUMBER": "Carte bancaire", "SECRET": "Secret technique",
    "CM_PHONE": "Téléphone / mobile money", "CM_NIU": "NIU", "CM_CNI": "CNI", "PERSON": "Personne",
    "EMAIL": "E-mail", "AMOUNT": "Montant", "ADDRESS": "Adresse", "ORGANIZATION": "Organisation",
}
PERIODS = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30), "all": None}


@dataclass(frozen=True)
class Filters:
    period: str = "7d"
    provider: str | None = None
    app: str | None = None
    action: str | None = None
    tz_minutes: int = 0  # décalage du navigateur, pour découper l'activité en heures/jours locaux


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = (len(ordered) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)


def _window(events: list[Event], f: Filters, now: datetime) -> tuple[datetime, datetime]:
    """Fenêtre alignée sur des heures (24 h) ou des jours locaux complets (7 j, 30 j) :
    la première barre n'est jamais une journée tronquée."""
    span = PERIODS.get(f.period, PERIODS["7d"])
    tz = timedelta(minutes=f.tz_minutes)
    if span is None:
        start = min((e.ts for e in events), default=now - timedelta(days=7))
        return start, now
    if span <= timedelta(hours=48):
        return _bucket_start(now - span + timedelta(hours=1), True, tz) - tz, now
    return _bucket_start(now - span + timedelta(days=1), False, tz) - tz, now


def _bucket_start(ts: datetime, hourly: bool, tz: timedelta) -> datetime:
    local = ts + tz
    if hourly:
        return local.replace(minute=0, second=0, microsecond=0)
    return local.replace(hour=0, minute=0, second=0, microsecond=0)


def summarize(events: list[Event], f: Filters, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    start, end = _window(events, f, now)
    in_window = [e for e in events if start <= e.ts <= end]

    # Valeurs disponibles pour les listes de filtres (avant filtrage par dimension).
    options = {
        "providers": sorted({e.provider for e in in_window}),
        "apps": sorted({e.app for e in in_window}),
        "actions": [a for a in ACTIONS if any(e.action == a for e in in_window)]
                   + sorted({e.action for e in in_window} - set(ACTIONS)),
    }
    selected = [
        e for e in in_window
        if (f.provider is None or e.provider == f.provider)
        and (f.app is None or e.app == f.app)
        and (f.action is None or e.action == f.action)
    ]

    total = len(selected)
    sensitive = [e for e in selected if e.types]
    by_action = Counter(e.action for e in selected)

    # Comparaison avec la période précédente de même durée (indicateur de tendance).
    previous = None
    if f.period in PERIODS and PERIODS[f.period] is not None:
        span = end - start
        prev = [e for e in events if start - span <= e.ts < start
                and (f.provider is None or e.provider == f.provider)
                and (f.app is None or e.app == f.app)
                and (f.action is None or e.action == f.action)]
        previous = {"total": len(prev), "block": sum(1 for e in prev if e.action == "block"),
                    "redact": sum(1 for e in prev if e.action == "redact")}

    # Activité dans le temps : par heure sur 48 h ou moins, sinon par jour.
    tz = timedelta(minutes=f.tz_minutes)
    hourly = (end - start) <= timedelta(hours=48)
    step = timedelta(hours=1) if hourly else timedelta(days=1)
    first = _bucket_start(start, hourly, tz)
    last = _bucket_start(end, hourly, tz)
    buckets: dict[datetime, Counter] = {}
    cursor = first
    while cursor <= last and len(buckets) < 2000:
        buckets[cursor] = Counter()
        cursor += step
    for e in selected:
        key = _bucket_start(e.ts, hourly, tz)
        buckets.setdefault(key, Counter())[e.action] += 1
    series_actions = [a for a in ACTIONS if by_action.get(a)] or ["allow"]
    timeline = [
        {"start": k.strftime("%Y-%m-%dT%H:%M"), **{a: c.get(a, 0) for a in series_actions}}
        for k, c in sorted(buckets.items())
    ]

    type_counts: Counter = Counter()
    type_events: Counter = Counter()
    for e in selected:
        for t, n in e.counts.items():
            type_counts[t] += n
        for t in e.types:
            type_events[t] += 1

    per_app: dict[str, Counter] = defaultdict(Counter)
    for e in selected:
        per_app[e.app]["total"] += 1
        per_app[e.app][e.action] += 1
    per_user: dict[str, Counter] = defaultdict(Counter)
    for e in sensitive:
        per_user[e.user]["sensitive"] += 1
        per_user[e.user][e.action] += 1

    latencies = [e.latency_ms for e in selected]

    return {
        "window": {"start": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "granularity": "hour" if hourly else "day"},
        "options": options,
        "kpis": {
            "total": total,
            "sensitive": len(sensitive),
            "sensitive_rate": round(len(sensitive) / total, 4) if total else 0.0,
            "block": by_action.get("block", 0),
            "redact": by_action.get("redact", 0),
            "allow": by_action.get("allow", 0),
            "monitor": by_action.get("monitor", 0),
            "latency_p50_ms": round(_percentile(latencies, 0.5), 2),
            "latency_p95_ms": round(_percentile(latencies, 0.95), 2),
            "previous": previous,
        },
        "timeline": {"series": series_actions, "labels": {a: ACTION_LABELS.get(a, a) for a in series_actions},
                     "points": timeline},
        "types": [
            {"type": t, "label": TYPE_LABELS.get(t, t), "occurrences": n, "requests": type_events[t]}
            for t, n in type_counts.most_common()
        ],
        "apps": [
            {"app": app, "total": c["total"], "block": c["block"], "redact": c["redact"]}
            for app, c in sorted(per_app.items(), key=lambda kv: -kv[1]["total"])
        ],
        "users": [
            {"user": u, "sensitive": c["sensitive"], "block": c["block"], "redact": c["redact"]}
            for u, c in sorted(per_user.items(), key=lambda kv: (-kv[1]["block"], -kv[1]["sensitive"]))[:10]
        ],
    }


def recent(events: list[Event], f: Filters, limit: int = 50, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    start, end = _window(events, f, now)
    rows = [
        e for e in events
        if start <= e.ts <= end
        and (f.provider is None or e.provider == f.provider)
        and (f.app is None or e.app == f.app)
        and (f.action is None or e.action == f.action)
    ]
    rows.sort(key=lambda e: e.ts, reverse=True)
    return [
        {"timestamp": e.ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "provider": e.provider, "app": e.app, "user": e.user,
         "action": e.action, "action_label": ACTION_LABELS.get(e.action, e.action),
         "types": [TYPE_LABELS.get(t, t) for t in e.types], "latency_ms": round(e.latency_ms, 2)}
        for e in rows[:limit]
    ]


#: Au-delà de ce délai sans signal, un poste est « silencieux » : extension désactivée,
#: supprimée, navigateur fermé ou passerelle injoignable depuis ce poste.
SILENT_AFTER_MIN = 15


def devices_report(devices: list, silent_after_min: int = SILENT_AFTER_MIN, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    limit = timedelta(minutes=silent_after_min)
    rows = []
    for d in devices:
        silent = now - d.ts > limit
        rows.append({"device_id": d.device_id, "last_seen": d.ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "minutes_ago": int((now - d.ts).total_seconds() // 60), "silent": silent,
                     "version": d.version, "managed": d.managed, "user": d.user})
    rows.sort(key=lambda r: (not r["silent"], -r["minutes_ago"]))
    return {"silent_after_min": silent_after_min, "total": len(rows),
            "active": sum(not r["silent"] for r in rows), "silent": sum(r["silent"] for r in rows),
            "managed": sum(r["managed"] for r in rows), "devices": rows}
