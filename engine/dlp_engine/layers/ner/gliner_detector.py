# SPDX-License-Identifier: AGPL-3.0-or-later
"""Couche 2 : NER avec un modèle GLiNER (noms, adresses, organisations...).

Dépendance optionnelle : `pip install -e "engine[ner]"`. Le modèle est
téléchargé depuis Hugging Face au premier lancement, puis mis en cache.
"""

from __future__ import annotations

from typing import Any

from ...models import Finding, severity_of

# Libellé en langage naturel donné au modèle -> type interne.
DEFAULT_LABELS: dict[str, str] = {
    "person": "PERSON",
    "address": "ADDRESS",
    "organization": "ORGANIZATION",
}

# Libellés supplémentaires pour mesurer le modèle seul sur les formats structurés.
EXTENDED_LABELS: dict[str, str] = {
    **DEFAULT_LABELS,
    "phone number": "CM_PHONE",
    "email": "EMAIL",
    "bank account number": "CM_RIB",
    "iban": "IBAN",
    "credit card number": "CARD_NUMBER",
    "tax identification number": "CM_NIU",
    "national id number": "CM_CNI",
    "monetary amount": "AMOUNT",
    "password": "SECRET",
    "api key": "SECRET",
}

DEFAULT_MODEL = "urchade/gliner_multi_pii-v1"


def chunk_text(text: str, max_chars: int = 1200, overlap: int = 150) -> list[tuple[int, str]]:
    """Découpe en morceaux (≈ 512 tokens) qui se chevauchent, coupés sur un espace."""
    if len(text) <= max_chars:
        return [(0, text)]
    chunks: list[tuple[int, str]] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        if end < len(text):
            cut = text.rfind(" ", start + max_chars // 2, end)
            if cut != -1:
                end = cut
        chunks.append((start, text[start:end]))
        if end >= len(text):
            break
        next_start = text.find(" ", max(start + 1, end - overlap), end)
        start = next_start + 1 if next_start != -1 else end
    return chunks


class GlinerDetector:
    layer = 2

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        labels: dict[str, str] | None = None,
        threshold: float = 0.5,
        model: Any = None,
        max_chars: int = 1200,
    ):
        self.labels = dict(labels or DEFAULT_LABELS)
        self.threshold = threshold
        self.max_chars = max_chars
        self.supported_types = frozenset(self.labels.values())
        self.model_name = model_name
        if model is None:
            try:
                from gliner import GLiNER
            except ImportError as exc:  # pragma: no cover - dépend de l'installation
                raise RuntimeError(
                    "GLiNER n'est pas installé : pip install -e \"engine[ner]\""
                ) from exc
            model = GLiNER.from_pretrained(model_name)
        self.model = model

    def detect(self, text: str) -> list[Finding]:
        findings: list[Finding] = []
        label_names = list(self.labels)
        for offset, chunk in chunk_text(text, self.max_chars):
            for ent in self.model.predict_entities(chunk, label_names, threshold=self.threshold):
                entity_type = self.labels.get(ent["label"])
                if entity_type is None:
                    continue
                start = offset + int(ent["start"])
                end = offset + int(ent["end"])
                findings.append(
                    Finding(
                        type=entity_type,
                        start=start,
                        end=end,
                        score=round(float(ent["score"]), 3),
                        layer=self.layer,
                        severity=severity_of(entity_type),
                        text=text[start:end],
                        detail={"model": self.model_name},
                    )
                )
        return findings
