# SPDX-License-Identifier: AGPL-3.0-or-later
"""Point d'entrée du moteur : exécute les couches, fusionne, calcule le risque."""

from __future__ import annotations

import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from .fusion import max_severity, merge, risk_score
from .layers.base import Detector
from .layers.rules import RulesDetector
from .models import Finding, Severity
from .redaction import Redaction, redact
from .spelled import digit_view


@dataclass
class ScanResult:
    findings: list[Finding]
    risk_score: float
    max_severity: Severity | None
    latency_ms: float
    redaction: Redaction | None = None


class Engine:
    def __init__(self, detectors: Sequence[Detector] | None = None):
        self.detectors: list[Detector] = list(detectors) if detectors else [RulesDetector()]

    @property
    def available_layers(self) -> list[int]:
        return sorted({d.layer for d in self.detectors})

    def scan(
        self,
        text: str,
        layers: Iterable[int] | None = None,
        with_redaction: bool = False,
    ) -> ScanResult:
        started = time.perf_counter()
        wanted = set(layers) if layers is not None else None
        raw: list[Finding] = []
        for detector in self.detectors:
            if wanted is None or detector.layer in wanted:
                raw.extend(detector.detect(text))
        raw.extend(self._spelled(text, wanted))
        findings = merge(raw)
        redaction = redact(text, findings) if with_redaction else None
        latency = (time.perf_counter() - started) * 1000
        return ScanResult(
            findings=findings,
            risk_score=risk_score(findings),
            max_severity=max_severity(findings),
            latency_ms=round(latency, 2),
            redaction=redaction,
        )

    def _spelled(self, text: str, wanted: set[int] | None) -> list[Finding]:
        """Numéros dictés en lettres : règles appliquées sur la vue chiffrée, ramenées au texte."""
        view = digit_view(text)
        if view is None:
            return []
        found: list[Finding] = []
        for detector in self.detectors:
            if detector.layer != 1 or (wanted is not None and 1 not in wanted):
                continue
            for f in detector.detect(view.text):
                mapped = view.to_original(f.start, f.end)
                if mapped is None:
                    continue
                start, end, _ = mapped
                found.append(Finding(type=f.type, start=start, end=end, score=f.score, layer=f.layer,
                                     severity=f.severity, text=text[start:end],
                                     detail={**f.detail, "spelled": True}))
        return found
