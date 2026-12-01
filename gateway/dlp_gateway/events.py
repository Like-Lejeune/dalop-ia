# SPDX-License-Identifier: AGPL-3.0-or-later
"""Événements de sécurité : uniquement des métadonnées, jamais de contenu.

Pour l'instant, une ligne JSON par événement dans le journal `dlp_gateway.events`.
En phase 2, ces lignes partiront par lots vers le plan de contrôle.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
import uuid
from typing import Any

logger = logging.getLogger("dlp_gateway.events")


def pseudonymize(user_id: str | None, key: str) -> str | None:
    if not user_id:
        return None
    if not key:
        # Sans clé, on ne remonte pas l'identifiant du tout plutôt qu'un hash devinable.
        return None
    digest = hmac.new(key.encode(), user_id.encode(), hashlib.sha256).hexdigest()
    return "u_" + digest[:16]


def build_event(
    *,
    provider: str,
    path: str,
    action: str,
    type_counts: dict[str, int],
    blocked_types: list[str],
    max_score: float,
    user_hash: str | None,
    app: str | None,
    latency_ms: float,
    channel: str = "api",
) -> dict[str, Any]:
    return {
        "event_id": f"evt_{uuid.uuid4().hex[:20]}",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "channel": channel,
        "provider": provider,
        "path": path,
        "app": app,
        "user_hash": user_hash,
        "action": action,
        "finding_types": sorted(type_counts),
        "counts": type_counts,
        "blocked_types": blocked_types,
        "max_score": round(max_score, 3),
        "inspection_latency_ms": round(latency_ms, 2),
    }


def build_heartbeat(*, device_id: str, version: str, managed: bool, user_hash: str | None) -> dict[str, Any]:
    """Signal de présence d'une extension : aucune donnée de contenu, aucun site visité."""
    return {
        "event_type": "heartbeat",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "channel": "browser",
        "device_id": device_id,
        "extension_version": version,
        "managed": managed,
        "user_hash": user_hash,
    }


def configure(path: str | None = None) -> None:
    """Écrit les événements en JSON, une ligne chacun : sortie standard ou fichier."""
    if any(getattr(h, "_dlp_events", False) for h in logger.handlers):
        return
    handler: logging.Handler = logging.FileHandler(path, encoding="utf-8") if path else logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    handler._dlp_events = True  # type: ignore[attr-defined]
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def emit(event: dict[str, Any]) -> None:
    logger.info(json.dumps(event, ensure_ascii=False))
