# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reconnaisseur de la couche 1 : une regex, une validation optionnelle, des mots de contexte.

Les reconnaisseurs ne sont plus écrits en Python : ils sont décrits dans les packs de règles
YAML (dlp_engine/packs/) et chargés par packs.py.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from ...models import Severity


@dataclass(frozen=True)
class Recognizer:
    name: str
    entity_type: str
    pattern: re.Pattern[str]  # le groupe nommé `value` est la partie signalée
    base_score: float
    validator: Callable[[str], bool] | None = None
    # Si la validation échoue, réessayer en retirant les blocs de fin
    # (utile pour un IBAN suivi d'un mot en majuscules).
    shrink_on_fail: bool = False
    positive_context: tuple[str, ...] = ()
    negative_context: tuple[str, ...] = ()
    require_context: bool = False
    context_window: int = 40
    context_boost: float = 0.15
    context_penalty: float = 0.4
    detail: Callable[[str], dict] | None = None
    tags: tuple[str, ...] = field(default=())
    label: str = ""
    severity: Severity | None = None  # None = gravité par défaut du type
    pack: str = ""
