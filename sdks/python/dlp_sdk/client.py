# SPDX-License-Identifier: AGPL-3.0-or-later
"""Client Python du moteur de détection.

Usage :

    from dlp_sdk import DLPClient

    dlp = DLPClient("http://moteur-dlp:8080")

    # 1. Savoir s'il y a des données sensibles
    result = dlp.scan("Virer 50 000 FCFA au 699 12 34 56", app="crm")
    if result.max_severity == "critical": ...

    # 2. Envoyer un prompt nettoyé à une IA puis remettre les vraies valeurs
    with dlp.protect() as p:
        safe_prompt = p.redact(prompt)
        answer = appeler_mon_llm(safe_prompt)
        print(p.restore(answer))
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import httpx

_TOKEN = re.compile(r"\[([A-Z]+)_(\d+)\]")
_SPACES = re.compile(r"\s+")


class DLPError(Exception):
    """Erreur renvoyée par le moteur (requête invalide, contenu trop long...)."""


class DLPUnavailable(DLPError):
    """Le moteur ne répond pas. Ne pas envoyer le contenu à l'IA dans ce cas."""


@dataclass(frozen=True)
class Finding:
    type: str
    start: int
    end: int
    score: float
    layer: int
    severity: str
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ScanResult:
    findings: list[Finding]
    risk_score: float
    max_severity: str | None
    redacted: str | None
    latency_ms: float

    @property
    def has_sensitive_data(self) -> bool:
        return bool(self.findings)

    @property
    def types(self) -> set[str]:
        return {f.type for f in self.findings}


@dataclass(frozen=True)
class Redacted:
    text: str
    mapping: dict[str, str]
    findings: list[Finding]


def restore(text: str, mapping: dict[str, str]) -> str:
    """Remet les vraies valeurs à la place des jetons. Se fait en local, sans réseau."""
    if not mapping:
        return text
    return _TOKEN.sub(lambda m: mapping.get(m.group(0), m.group(0)), text)


class DLPClient:
    def __init__(
        self,
        base_url: str = "http://localhost:8080",
        *,
        timeout: float = 5.0,
        api_key: str | None = None,
        http_client: httpx.Client | None = None,
    ):
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._http = http_client or httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout, headers=headers)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "DLPClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # ----------------------------------------------------------------- #

    def health(self) -> dict:
        return self._request("GET", "/health")

    def scan(
        self,
        content: str,
        *,
        app: str | None = None,
        account: str = "unknown",
        user_hash: str | None = None,
        layers: list[int] | None = None,
        return_redacted: bool = False,
    ) -> ScanResult:
        body = {
            "content": content,
            "context": {"app": app, "account": account, "channel": "sdk", "user_hash": user_hash},
            "options": {"layers": layers, "return_redacted": return_redacted},
        }
        data = self._request("POST", "/v1/scan", json=body)
        return ScanResult(
            findings=[_finding(f) for f in data["findings"]],
            risk_score=data["risk_score"],
            max_severity=data["max_severity"],
            redacted=data.get("redacted"),
            latency_ms=data["latency_ms"],
        )

    def redact(self, content: str, *, layers: list[int] | None = None) -> Redacted:
        data = self._request("POST", "/v1/redact", json={"content": content, "layers": layers})
        return Redacted(text=data["redacted"], mapping=data["mapping"], findings=[_finding(f) for f in data["findings"]])

    def protect(self) -> "ProtectSession":
        return ProtectSession(self)

    # ----------------------------------------------------------------- #

    def _request(self, method: str, path: str, **kwargs: Any) -> dict:
        try:
            response = self._http.request(method, path, **kwargs)
        except httpx.TransportError as exc:
            raise DLPUnavailable(f"moteur DaLoP IA injoignable : {exc}") from exc
        if response.status_code >= 500:
            raise DLPUnavailable(f"moteur DaLoP IA en erreur ({response.status_code})")
        if response.status_code >= 400:
            raise DLPError(f"requête refusée par le moteur ({response.status_code}) : {response.text[:200]}")
        return response.json()


class ProtectSession:
    """Masque plusieurs textes avec des jetons cohérents, puis restaure les réponses.

    Le moteur numérote les jetons à chaque appel ; la session les renumérote pour
    qu'une même valeur garde le même jeton sur toute la conversation.
    """

    def __init__(self, client: DLPClient):
        self._client = client
        self.mapping: dict[str, str] = {}
        self._by_value: dict[tuple[str, str], str] = {}
        self._counters: dict[str, int] = {}
        self.findings: list[Finding] = []

    def __enter__(self) -> "ProtectSession":
        return self

    def __exit__(self, *exc: object) -> None:
        # Efface les vraies valeurs de la mémoire de la session.
        self.mapping.clear()
        self._by_value.clear()

    def redact(self, content: str) -> str:
        result = self._client.redact(content)
        self.findings.extend(result.findings)
        renames: dict[str, str] = {}
        for token, value in result.mapping.items():
            label = _TOKEN.fullmatch(token).group(1) if _TOKEN.fullmatch(token) else token
            key = (label, _SPACES.sub("", value).lower())
            session_token = self._by_value.get(key)
            if session_token is None:
                self._counters[label] = self._counters.get(label, 0) + 1
                session_token = f"[{label}_{self._counters[label]}]"
                self._by_value[key] = session_token
                self.mapping[session_token] = value
            renames[token] = session_token
        return _TOKEN.sub(lambda m: renames.get(m.group(0), m.group(0)), result.text)

    def restore(self, text: str) -> str:
        return restore(text, self.mapping)


def _finding(data: dict) -> Finding:
    return Finding(
        type=data["type"], start=data["start"], end=data["end"], score=data["score"],
        layer=data["layer"], severity=data["severity"], detail=data.get("detail") or {},
    )
