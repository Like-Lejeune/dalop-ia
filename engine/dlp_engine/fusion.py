# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fusion des détections de toutes les couches et score de risque global."""

from __future__ import annotations

from collections.abc import Iterable

from .models import Finding, Severity


def _priority(f: Finding) -> tuple:
    # 1. Les couches basses (règles validées) priment sur les couches statistiques.
    # 2. Puis la gravité, 3. la longueur (un IBAN contient un RIB), 4. le score.
    return (f.layer, -f.severity.rank, -f.length, -f.score)


def merge(findings: Iterable[Finding]) -> list[Finding]:
    """Supprime les chevauchements en gardant la détection la plus prioritaire."""
    kept: list[Finding] = []
    for candidate in sorted(findings, key=_priority):
        if any(candidate.overlaps(k) for k in kept):
            continue
        kept.append(candidate)
    return sorted(kept, key=lambda f: (f.start, f.end))


def risk_score(findings: Iterable[Finding]) -> float:
    return round(max((f.severity.weight * f.score for f in findings), default=0.0), 3)


def max_severity(findings: Iterable[Finding]) -> Severity | None:
    return max((f.severity for f in findings), key=lambda s: s.rank, default=None)
