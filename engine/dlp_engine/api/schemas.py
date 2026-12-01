# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schémas d'entrée et de sortie de l'API du moteur."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

MAX_CONTENT_CHARS = 1_000_000


class ScanContext(BaseModel):
    app: str | None = Field(default=None, examples=["chatgpt.com"])
    account: Literal["personal", "corporate", "unknown"] = "unknown"
    channel: Literal["browser", "api", "desktop", "proxy", "sdk"] | None = None
    user_hash: str | None = None


class ScanOptions(BaseModel):
    layers: list[int] | None = Field(default=None, description="Couches à exécuter ; toutes par défaut.")
    return_redacted: bool = False


class ScanRequest(BaseModel):
    content: str = Field(max_length=MAX_CONTENT_CHARS)
    context: ScanContext = Field(default_factory=ScanContext)
    options: ScanOptions = Field(default_factory=ScanOptions)


class FindingOut(BaseModel):
    type: str
    start: int
    end: int
    score: float
    layer: int
    severity: str
    detail: dict | None = None


class ScanResponse(BaseModel):
    findings: list[FindingOut]
    risk_score: float
    max_severity: str | None
    redacted: str | None = None
    latency_ms: float


class RedactRequest(BaseModel):
    content: str = Field(max_length=MAX_CONTENT_CHARS)
    layers: list[int] | None = None


class RedactResponse(BaseModel):
    redacted: str
    mapping: dict[str, str] = Field(description="Jeton -> valeur d'origine. Ne jamais journaliser.")
    findings: list[FindingOut]
    latency_ms: float


class RestoreRequest(BaseModel):
    content: str = Field(max_length=MAX_CONTENT_CHARS)
    mapping: dict[str, str]


class RestoreResponse(BaseModel):
    restored: str


class HealthResponse(BaseModel):
    status: str
    version: str
    layers: list[int]
