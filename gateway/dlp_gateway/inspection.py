# SPDX-License-Identifier: AGPL-3.0-or-later
"""Analyse et masquage du corps d'une requête destinée à un fournisseur d'IA.

On ne touche qu'aux champs qui portent du contenu (messages, system, input, arguments
d'outils...). Les champs techniques (modèle, rôle, identifiants, images en base64)
ne sont ni analysés ni modifiés.
"""

from __future__ import annotations

import copy
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from dlp_engine import Engine, Finding, RedactionSession

from .config import Settings

# Clés dont la valeur (et tout ce qu'elle contient) est du contenu utilisateur.
CONTENT_KEYS = frozenset({"content", "text", "input", "system", "instructions", "arguments", "prompt", "messages"})
# Clés techniques à ne jamais analyser, même à l'intérieur d'un contenu.
SKIP_KEYS = frozenset({
    "type", "role", "id", "name", "model", "tool_use_id", "tool_call_id", "call_id", "media_type",
    "data", "url", "image_url", "file_id", "cache_control", "signature", "detail", "format",
})


@dataclass
class Inspection:
    body: Any                                 # corps à envoyer (masqué ou d'origine)
    session: RedactionSession
    findings: list[Finding] = field(default_factory=list)
    blocked_types: list[str] = field(default_factory=list)
    action: str = "allow"                     # allow | redact | block | monitor

    @property
    def type_counts(self) -> dict[str, int]:
        return dict(Counter(f.type for f in self.findings))


def _walk(node: Any, visit, in_content: bool) -> Any:
    if isinstance(node, dict):
        return {
            k: (v if k in SKIP_KEYS else _walk(v, visit, in_content or k in CONTENT_KEYS))
            for k, v in node.items()
        }
    if isinstance(node, list):
        return [_walk(item, visit, in_content) for item in node]
    if isinstance(node, str) and in_content:
        return visit(node)
    return node


def inspect_request(body: Any, engine: Engine, settings: Settings) -> Inspection:
    session = RedactionSession()
    all_findings: list[Finding] = []

    def visit(text: str) -> str:
        findings = [f for f in engine.scan(text).findings if f.score >= settings.min_score]
        all_findings.extend(findings)
        return session.redact(text, findings) if findings else text

    redacted_body = _walk(copy.deepcopy(body), visit, in_content=False)
    blocked = sorted({f.type for f in all_findings if f.type in settings.block_types})

    if settings.mode == "monitor":
        action, out = ("monitor" if all_findings else "allow"), body
    elif blocked:
        action, out = "block", body
    elif all_findings:
        action, out = "redact", redacted_body
    else:
        action, out = "allow", body

    return Inspection(body=out, session=session, findings=all_findings, blocked_types=blocked, action=action)


def restore_json(node: Any, session: RedactionSession) -> Any:
    """Remet les vraies valeurs dans toutes les chaînes d'une réponse JSON."""
    if not session.mapping:
        return node
    if isinstance(node, dict):
        return {k: restore_json(v, session) for k, v in node.items()}
    if isinstance(node, list):
        return [restore_json(v, session) for v in node]
    if isinstance(node, str):
        return session.restore(node)
    return node
