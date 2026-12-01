# SPDX-License-Identifier: AGPL-3.0-or-later
"""Types de base partagés par toutes les couches du moteur."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    @property
    def weight(self) -> float:
        return SEVERITY_WEIGHTS[self]

    @property
    def rank(self) -> int:
        return SEVERITY_RANKS[self]


SEVERITY_WEIGHTS = {
    Severity.CRITICAL: 1.0,
    Severity.HIGH: 0.8,
    Severity.MEDIUM: 0.5,
    Severity.LOW: 0.2,
}
SEVERITY_RANKS = {
    Severity.CRITICAL: 4,
    Severity.HIGH: 3,
    Severity.MEDIUM: 2,
    Severity.LOW: 1,
}

# Gravité par défaut de chaque type de donnée. Les packs sectoriels pourront
# surcharger ces valeurs plus tard.
DEFAULT_SEVERITIES: dict[str, Severity] = {
    "CM_RIB": Severity.CRITICAL,
    "IBAN": Severity.CRITICAL,
    "CARD_NUMBER": Severity.CRITICAL,
    "SECRET": Severity.CRITICAL,
    "CM_PHONE": Severity.HIGH,
    "CM_NIU": Severity.HIGH,
    "CM_CNI": Severity.HIGH,
    "PERSON": Severity.HIGH,
    "EMAIL": Severity.MEDIUM,
    "AMOUNT": Severity.MEDIUM,
    "ADDRESS": Severity.MEDIUM,
    "ORGANIZATION": Severity.LOW,
}

# Libellé utilisé dans les jetons de masquage : [RIB_1], [PERSONNE_2]...
REDACTION_LABELS: dict[str, str] = {
    "CM_RIB": "RIB",
    "IBAN": "IBAN",
    "CARD_NUMBER": "CARTE",
    "SECRET": "SECRET",
    "CM_PHONE": "TELEPHONE",
    "CM_NIU": "NIU",
    "CM_CNI": "CNI",
    "PERSON": "PERSONNE",
    "EMAIL": "EMAIL",
    "AMOUNT": "MONTANT",
    "ADDRESS": "ADRESSE",
    "ORGANIZATION": "ORGANISATION",
}


# Libellés lisibles (français), affichés aux utilisateurs et dans la console.
TYPE_LABELS: dict[str, str] = {
    "CM_RIB": "RIB", "IBAN": "IBAN", "CARD_NUMBER": "Carte bancaire", "SECRET": "Secret technique",
    "CM_PHONE": "Téléphone", "CM_NIU": "NIU", "CM_CNI": "CNI", "PERSON": "Personne", "EMAIL": "E-mail",
    "AMOUNT": "Montant", "ADDRESS": "Adresse", "ORGANIZATION": "Organisation",
}


def register_type(entity_type: str, *, label: str | None = None, severity: Severity | None = None,
                  redaction_label: str | None = None) -> None:
    """Déclare un type de donnée venant d'un pack de règles (ex. un matricule interne).

    Les types déjà connus gardent leurs valeurs par défaut sauf si le pack en fournit d'autres.
    """
    if label:
        TYPE_LABELS.setdefault(entity_type, label)
    if severity is not None:
        DEFAULT_SEVERITIES.setdefault(entity_type, severity)
    if redaction_label:
        REDACTION_LABELS.setdefault(entity_type, redaction_label)


def severity_of(entity_type: str) -> Severity:
    return DEFAULT_SEVERITIES.get(entity_type, Severity.MEDIUM)


def label_of(entity_type: str) -> str:
    return TYPE_LABELS.get(entity_type, entity_type)


@dataclass
class Finding:
    """Une donnée sensible détectée dans le texte (positions en caractères, fin exclue)."""

    type: str
    start: int
    end: int
    score: float
    layer: int
    severity: Severity
    text: str = field(repr=False, default="")
    detail: dict[str, Any] = field(default_factory=dict)

    @property
    def length(self) -> int:
        return self.end - self.start

    def overlaps(self, other: "Finding") -> bool:
        return self.start < other.end and other.start < self.end

    def to_dict(self, include_text: bool = False) -> dict[str, Any]:
        data = asdict(self)
        data["severity"] = self.severity.value
        if not include_text:
            data.pop("text")
        if not self.detail:
            data.pop("detail")
        return data
