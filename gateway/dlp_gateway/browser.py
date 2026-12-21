# SPDX-License-Identifier: AGPL-3.0-or-later
"""Routes utilisées par l'extension navigateur.

POST /dlp/v1/browser/inspect
    L'extension envoie le texte qu'un utilisateur s'apprête à soumettre sur un site d'IA
    (chatgpt.com, claude.ai...). La passerelle l'analyse avec le moteur, écrit un événement
    (métadonnées seulement) et renvoie les types détectés. Le texte n'est ni stocké ni journalisé.
    Protégée par un jeton partagé (en-tête X-DLP-Extension-Token) : un en-tête personnalisé
    oblige le navigateur à une vérification CORS que la passerelle n'accorde pas, donc une
    page web ordinaire ne peut pas appeler cette route ; seule l'extension le peut.

GET /dlp/v1/browser/sites
    Profils des sites d'IA (sélecteurs de la zone de saisie et du bouton d'envoi). Intégrés au
    moteur, remplaçables par un paquet signé : quand un site change sa page, les postes se
    corrigent sans nouvelle version de l'extension. Protégée par le même jeton.

GET /dlp-test/
    Page d'essai qui imite l'interface d'un assistant d'IA, pour essayer l'extension sans
    envoyer de données à un vrai service.
"""

from __future__ import annotations

import secrets
import time
from collections import Counter
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from dlp_engine.models import label_of
from dlp_engine.redaction import RedactionSession
from dlp_engine import sites_ia

from . import events
from .config import Settings

TEST_PAGE = Path(__file__).parent / "static" / "dlp-test.html"


class BrowserInspectRequest(BaseModel):
    content: str = Field(max_length=200_000)
    site: str = Field(max_length=120, description="Nom d'hôte du site d'IA, ex. chatgpt.com")
    trigger: Literal["submit", "paste", "test"] = "submit"  # test = essai de connexion, non journalisé
    user: str | None = Field(default=None, max_length=200)
    extension_version: str | None = Field(default=None, max_length=20)


class BrowserFinding(BaseModel):
    type: str
    label: str
    severity: str
    score: float


class BrowserInspectResponse(BaseModel):
    action: str                     # allow | redact (mode mask) | monitor (mode observe)
    mode: str
    #: Texte à envoyer à la place de l'original (mode mask, seulement si quelque chose est masqué).
    #: Jamais conservé côté passerelle.
    redacted_content: str | None = None
    findings: list[BrowserFinding]
    counts: dict[str, int]
    max_severity: str | None
    latency_ms: float


class HeartbeatRequest(BaseModel):
    #: identifiant aléatoire tiré par l'extension à l'installation (ne désigne pas une personne)
    device_id: str = Field(pattern=r"^[A-Za-z0-9-]{8,64}$")
    user: str | None = Field(default=None, max_length=200)
    extension_version: str = Field(default="", max_length=20)
    managed: bool = False  # réglages imposés par l'organisation (stratégie de groupe)


def register_browser_routes(app: FastAPI, settings: Settings) -> None:
    def check_token(token: str | None) -> None:
        if not settings.extension_token:
            raise HTTPException(503, "Route navigateur désactivée : DLP_EXTENSION_TOKEN n'est pas défini.")
        if not token or not secrets.compare_digest(token.encode(), settings.extension_token.encode()):
            raise HTTPException(401, "Jeton d'extension invalide.")

    @app.post("/dlp/v1/browser/heartbeat")
    def browser_heartbeat(
        req: HeartbeatRequest,
        x_dlp_extension_token: str | None = Header(default=None),
    ) -> dict:
        """Signal de présence : la console repère les postes dont l'extension s'est tue."""
        check_token(x_dlp_extension_token)
        events.emit(events.build_heartbeat(
            device_id=req.device_id, version=req.extension_version, managed=req.managed,
            user_hash=events.pseudonymize(req.user, settings.user_hash_key),
        ))
        return {"status": "ok", "mode": settings.browser_mode, "fail_mode": settings.browser_fail_mode}

    @app.post("/dlp/v1/browser/inspect", response_model=BrowserInspectResponse)
    async def browser_inspect(
        req: BrowserInspectRequest,
        x_dlp_extension_token: str | None = Header(default=None),
    ) -> BrowserInspectResponse:
        check_token(x_dlp_extension_token)

        started = time.perf_counter()
        result = await run_in_threadpool(app.state.engine.scan, req.content)
        findings = [f for f in result.findings if f.score >= settings.min_score]
        latency = (time.perf_counter() - started) * 1000

        redacted = None
        if not findings:
            action = "allow"
        elif settings.browser_mode == "mask":
            # Les jetons sont propres à cette demande ; la correspondance n'est gardée nulle part.
            redacted = RedactionSession().redact(req.content, findings)
            action = "redact"
        else:  # observe : rien n'est modifié, la détection est seulement signalée
            action = "monitor"
        counts = dict(Counter(f.type for f in findings))
        site = req.site.strip().lower()[:120] or "inconnu"

        if req.trigger != "test":  # l'essai de connexion des réglages n'est pas une vraie demande
            events.emit(events.build_event(
                provider=site, path=req.trigger, action=action, type_counts=counts, blocked_types=[],
                max_score=max((f.score for f in findings), default=0.0),
                user_hash=events.pseudonymize(req.user, settings.user_hash_key),
                app="navigateur", latency_ms=latency, channel="browser",
            ))

        best = {}
        for f in findings:
            if f.type not in best or f.score > best[f.type].score:
                best[f.type] = f
        ordered = sorted(best.values(), key=lambda f: (-f.severity.rank, f.type))
        return BrowserInspectResponse(
            action=action,
            mode=settings.browser_mode,
            redacted_content=redacted,
            findings=[BrowserFinding(type=f.type, label=label_of(f.type),
                                     severity=f.severity.value, score=f.score) for f in ordered],
            counts=counts,
            max_severity=ordered[0].severity.value if ordered else None,
            latency_ms=round(latency, 2),
        )

    @app.get("/dlp/v1/browser/sites")
    def browser_sites(x_dlp_extension_token: str | None = Header(default=None)) -> dict:
        """Profils des sites d'IA pour l'extension (données uniquement, jamais de code)."""
        check_token(x_dlp_extension_token)
        profils = sites_ia.charger()
        return {"version": profils["version"], "source": profils["source"], "sites": profils["sites"]}

    @app.get("/dlp-test/", include_in_schema=False)
    def test_page() -> FileResponse:
        return FileResponse(TEST_PAGE, media_type="text/html; charset=utf-8")
