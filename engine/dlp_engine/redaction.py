# SPDX-License-Identifier: AGPL-3.0-or-later
"""Masquage réversible : remplace chaque donnée par un jeton cohérent.

La même valeur reçoit toujours le même jeton dans un texte ([PERSONNE_1] partout),
ce qui garde le texte compréhensible pour l'IA. La table de correspondance
permet de restaurer les vraies valeurs dans la réponse (passerelle, flux C).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from .models import REDACTION_LABELS, Finding

_SPACES = re.compile(r"\s+")


@dataclass
class Redaction:
    text: str
    mapping: dict[str, str]  # jeton -> valeur d'origine


def _key(f: Finding, original: str) -> tuple[str, str]:
    return f.type, _SPACES.sub("", original).lower()


class RedactionSession:
    """Masque plusieurs textes avec les mêmes jetons.

    Utile pour une conversation : si « Jean Mbarga » apparaît dans le message
    système et dans le 3e message, il devient [PERSONNE_1] dans les deux.
    """

    def __init__(self) -> None:
        self.counters: dict[str, int] = {}
        self.tokens: dict[tuple[str, str], str] = {}
        self.mapping: dict[str, str] = {}

    def redact(self, text: str, findings: Sequence[Finding]) -> str:
        """`findings` ne doit pas contenir de chevauchements (voir fusion.merge)."""
        parts: list[str] = []
        cursor = 0
        for f in sorted(findings, key=lambda x: x.start):
            if f.start < cursor:
                raise ValueError("détections qui se chevauchent : appeler fusion.merge d'abord")
            original = text[f.start : f.end]
            parts.append(text[cursor : f.start])
            parts.append(self._token(f, original))
            cursor = f.end
        parts.append(text[cursor:])
        return "".join(parts)

    def restore(self, text: str) -> str:
        return restore(text, self.mapping)

    def _token(self, f: Finding, original: str) -> str:
        key = _key(f, original)
        token = self.tokens.get(key)
        if token is None:
            label = REDACTION_LABELS.get(f.type, f.type)
            self.counters[label] = self.counters.get(label, 0) + 1
            token = f"[{label}_{self.counters[label]}]"
            self.tokens[key] = token
            self.mapping[token] = original
        return token


def redact(text: str, findings: Sequence[Finding]) -> Redaction:
    """Masque un texte isolé. `findings` ne doit pas contenir de chevauchements."""
    session = RedactionSession()
    return Redaction(text=session.redact(text, findings), mapping=session.mapping)


def restore(text: str, mapping: dict[str, str]) -> str:
    """Remet les vraies valeurs à la place des jetons."""
    if not mapping:
        return text
    pattern = re.compile("|".join(re.escape(t) for t in sorted(mapping, key=len, reverse=True)))
    return pattern.sub(lambda m: mapping[m.group(0)], text)
