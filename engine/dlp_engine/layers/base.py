# SPDX-License-Identifier: AGPL-3.0-or-later
"""Interface commune à toutes les couches de détection."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..models import Finding


@runtime_checkable
class Detector(Protocol):
    #: Numéro de couche (1 = règles, 2 = NER, 3 = classifieur, 4 = EDM, 5 = LLM).
    layer: int
    #: Types de données que la couche sait détecter (sert au banc d'essai).
    supported_types: frozenset[str]

    def detect(self, text: str) -> list[Finding]:
        ...
