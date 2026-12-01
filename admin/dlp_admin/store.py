# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lecture incrémentale du journal d'événements (JSON, une ligne par événement).

Le fichier est relu seulement depuis la dernière position connue ; s'il a été vidé ou
remplacé (nouveau déploiement), il est relu depuis le début.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MAX_EVENTS = 500_000


@dataclass(frozen=True)
class Heartbeat:
    """Dernier signal de présence d'un poste équipé de l'extension."""
    device_id: str
    ts: datetime
    version: str
    managed: bool
    user: str


@dataclass(frozen=True)
class Event:
    ts: datetime
    provider: str
    app: str
    user: str
    action: str
    types: tuple[str, ...]
    counts: dict[str, int]
    latency_ms: float
    raw: dict[str, Any]


def parse_event(data: dict[str, Any]) -> Event | None:
    try:
        ts = datetime.strptime(data["timestamp"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (KeyError, TypeError, ValueError):
        return None
    counts = data.get("counts") or {}
    return Event(
        ts=ts,
        provider=str(data.get("provider") or "inconnu"),
        app=str(data.get("app") or "non renseignée"),
        user=str(data.get("user_hash") or "anonyme"),
        action=str(data.get("action") or "inconnue"),
        types=tuple(sorted(data.get("finding_types") or counts.keys())),
        counts={str(k): int(v) for k, v in counts.items()},
        latency_ms=float(data.get("inspection_latency_ms") or 0.0),
        raw=data,
    )


def parse_heartbeat(data: dict[str, Any]) -> Heartbeat | None:
    try:
        ts = datetime.strptime(data["timestamp"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        device = str(data["device_id"])[:64]
    except (KeyError, TypeError, ValueError):
        return None
    return Heartbeat(device_id=device, ts=ts, version=str(data.get("extension_version") or ""),
                     managed=bool(data.get("managed")), user=str(data.get("user_hash") or "anonyme"))


class EventStore:
    def __init__(self, path: str | os.PathLike[str]):
        self.path = Path(path)
        self._events: list[Event] = []
        self._devices: dict[str, Heartbeat] = {}
        self._offset = 0
        self._inode: tuple[int, int] | None = None
        self._invalid = 0
        self._lock = threading.Lock()

    @property
    def invalid_lines(self) -> int:
        return self._invalid

    def events(self) -> list[Event]:
        with self._lock:
            self._refresh()
            return list(self._events)

    def devices(self) -> list[Heartbeat]:
        with self._lock:
            self._refresh()
            return list(self._devices.values())

    def _refresh(self) -> None:
        try:
            stat = self.path.stat()
        except FileNotFoundError:
            self._reset()
            return
        identity = (stat.st_dev, stat.st_ino)
        if identity != self._inode or stat.st_size < self._offset:
            self._reset()
            self._inode = identity
        if stat.st_size == self._offset:
            return
        with self.path.open("rb") as fh:
            fh.seek(self._offset)
            chunk = fh.read()
        # Ne traiter que les lignes complètes : la dernière peut être en cours d'écriture.
        end = chunk.rfind(b"\n") + 1
        if end == 0:
            return
        self._offset += end
        for line in chunk[:end].decode("utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                data = None
            if isinstance(data, dict) and data.get("event_type") == "heartbeat":
                beat = parse_heartbeat(data)
                if beat is None:
                    self._invalid += 1
                elif beat.device_id not in self._devices or self._devices[beat.device_id].ts <= beat.ts:
                    self._devices[beat.device_id] = beat
                continue
            event = parse_event(data) if isinstance(data, dict) else None
            if event is None:
                self._invalid += 1
                continue
            self._events.append(event)
        if len(self._events) > MAX_EVENTS:
            del self._events[: len(self._events) - MAX_EVENTS]

    def _reset(self) -> None:
        self._events = []
        self._devices = {}
        self._offset = 0
        self._invalid = 0
        self._inode = None
