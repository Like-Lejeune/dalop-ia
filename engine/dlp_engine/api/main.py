# SPDX-License-Identifier: AGPL-3.0-or-later
"""API HTTP du moteur de détection.

Lancement local :  uvicorn dlp_engine.api.main:app --reload --port 8080
Variables d'environnement :
  DLP_ENABLE_NER=1        active la couche 2 (GLiNER, dépendance [ner])
  DLP_NER_MODEL=<nom>     modèle Hugging Face ou dossier (défaut : celui du paquet signé actif, sinon
                          urchade/gliner_multi_pii-v1)
  DLP_PAQUETS_DIR         dossier des paquets signés installés (python -m dlp_engine.paquets)
  DLP_NER_THRESHOLD=0.5   seuil de confiance de la couche 2
"""

from __future__ import annotations

import logging
import os

from fastapi import FastAPI

from .. import __version__
from ..layers.rules import RulesDetector
from ..models import Finding
from ..pipeline import Engine
from ..redaction import restore
from .schemas import (
    FindingOut,
    HealthResponse,
    RedactRequest,
    RedactResponse,
    RestoreRequest,
    RestoreResponse,
    ScanRequest,
    ScanResponse,
)

# Règle de sécurité : on ne journalise JAMAIS le contenu analysé, seulement des métadonnées.
logger = logging.getLogger("dlp_engine")


def build_engine() -> Engine:
    detectors: list = [RulesDetector()]
    if os.getenv("DLP_ENABLE_NER", "0") == "1":
        from ..layers.ner import DEFAULT_MODEL, GlinerDetector
        from ..layers.rules.packs import active_bundle_dir

        detectors.append(
            GlinerDetector(
                # Priorité : DLP_NER_MODEL, puis le modèle du paquet signé actif, puis le modèle public.
                model_name=os.getenv("DLP_NER_MODEL") or str(active_bundle_dir("modeles/gliner") or DEFAULT_MODEL),
                threshold=float(os.getenv("DLP_NER_THRESHOLD", "0.5")),
            )
        )
    return Engine(detectors)


def _out(findings: list[Finding]) -> list[FindingOut]:
    return [FindingOut(**f.to_dict()) for f in findings]


def create_app(engine: Engine | None = None) -> FastAPI:
    app = FastAPI(
        title="DaLoP IA — moteur de détection",
        version=__version__,
        description="Détecte et masque les données sensibles avant leur envoi à un outil d'IA.",
    )
    app.state.engine = engine or build_engine()

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok", version=__version__, layers=app.state.engine.available_layers)

    @app.post("/v1/scan", response_model=ScanResponse)
    def scan(req: ScanRequest) -> ScanResponse:
        result = app.state.engine.scan(
            req.content, layers=req.options.layers, with_redaction=req.options.return_redacted
        )
        logger.info(
            "scan app=%s channel=%s findings=%d risk=%.2f latency_ms=%.1f",
            req.context.app, req.context.channel, len(result.findings), result.risk_score, result.latency_ms,
        )
        return ScanResponse(
            findings=_out(result.findings),
            risk_score=result.risk_score,
            max_severity=result.max_severity.value if result.max_severity else None,
            redacted=result.redaction.text if result.redaction else None,
            latency_ms=result.latency_ms,
        )

    @app.post("/v1/redact", response_model=RedactResponse)
    def redact_endpoint(req: RedactRequest) -> RedactResponse:
        result = app.state.engine.scan(req.content, layers=req.layers, with_redaction=True)
        assert result.redaction is not None
        return RedactResponse(
            redacted=result.redaction.text,
            mapping=result.redaction.mapping,
            findings=_out(result.findings),
            latency_ms=result.latency_ms,
        )

    @app.post("/v1/restore", response_model=RestoreResponse)
    def restore_endpoint(req: RestoreRequest) -> RestoreResponse:
        return RestoreResponse(restored=restore(req.content, req.mapping))

    return app


app = create_app()
