# SPDX-License-Identifier: AGPL-3.0-or-later
"""Couche 1 : exécute les reconnaisseurs et applique validations et contexte."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from ...models import Finding, severity_of
from .packs import BUILTIN_DIR, Pack, PackError, active_bundle_dir, env_rules_dir, load_packs, recognizers_of
from .recognizers import Recognizer


def _normalize(text: str) -> str:
    """Minuscules sans accents, même longueur que l'entrée (positions conservées)."""
    out = []
    for ch in text:
        decomposed = unicodedata.normalize("NFD", ch.lower())
        base = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
        out.append(base[:1] if base else ch)
    return "".join(out)


def _contains_any(window: str, words: Iterable[str]) -> bool:
    for word in words:
        w = _normalize(word)
        # Mots courts : exiger une frontière de mot pour éviter « om » dans « nom ».
        if len(w.strip()) <= 3:
            if re.search(rf"(?<![a-z]){re.escape(w.strip())}(?![a-z])", window):
                return True
        elif w in window:
            return True
    return False


class RulesDetector:
    layer = 1

    def __init__(
        self,
        recognizers: Iterable[Recognizer] | None = None,
        threshold: float = 0.5,
        rules_dir: str | None = None,
        bundle_dir: str | None = None,
    ):
        """Sans `recognizers`, charge les packs intégrés, ceux du paquet signé actif
        (`bundle_dir` ou DLP_PAQUETS_DIR) et ceux de `rules_dir` (ou DLP_RULES_DIR)."""
        self.packs: list[Pack] = []
        if recognizers is None:
            self.packs = load_packs(extra_dir=rules_dir or env_rules_dir(),
                                    bundle_dir=bundle_dir or active_bundle_dir())
            for pack in self.packs:
                if pack.source.resolve().parent != BUILTIN_DIR:
                    errors = check_examples(pack)
                    if errors:
                        raise PackError(f"{pack.source} : exemples non vérifiés\n  - " + "\n  - ".join(errors))
            recognizers = recognizers_of(self.packs)
        self.recognizers = tuple(recognizers)
        self.threshold = threshold
        self.supported_types = frozenset(r.entity_type for r in self.recognizers)

    def detect(self, text: str) -> list[Finding]:
        normalized = _normalize(text)
        findings: list[Finding] = []
        for rec in self.recognizers:
            for match in rec.pattern.finditer(text):
                finding = self._evaluate(rec, match, text, normalized)
                if finding is not None:
                    findings.append(finding)
        return findings

    # ------------------------------------------------------------------ #

    def _evaluate(self, rec: Recognizer, match: re.Match[str], text: str, normalized: str) -> Finding | None:
        start, end = match.span("value")
        value = text[start:end]

        if rec.validator is not None and not rec.validator(value):
            if not rec.shrink_on_fail:
                return None
            shrunk = self._shrink(rec, value)
            if shrunk is None:
                return None
            value = shrunk
            end = start + len(value)

        window_start = max(0, start - rec.context_window)
        before = normalized[window_start:start]
        after = normalized[end : end + 15]
        has_positive = bool(rec.positive_context) and _contains_any(before + " " + after, rec.positive_context)
        has_negative = bool(rec.negative_context) and _contains_any(before, rec.negative_context)

        if rec.require_context and not has_positive:
            return None

        score = rec.base_score
        if has_positive:
            score += rec.context_boost
        if has_negative:
            score -= rec.context_penalty
        score = round(max(0.0, min(1.0, score)), 3)
        if score < self.threshold:
            return None

        detail: dict = {"recognizer": rec.name}
        if rec.pack:
            detail["pack"] = rec.pack
        if rec.tags:
            detail["kind"] = rec.tags[0]
        if rec.detail is not None:
            detail.update(rec.detail(value))

        return Finding(
            type=rec.entity_type,
            start=start,
            end=end,
            score=score,
            layer=self.layer,
            severity=rec.severity or severity_of(rec.entity_type),
            text=value,
            detail=detail,
        )

    @staticmethod
    def _shrink(rec: Recognizer, value: str) -> str | None:
        parts = value.split(" ")
        while len(parts) > 1:
            parts = parts[:-1]
            candidate = " ".join(parts)
            if rec.validator is not None and rec.validator(candidate):
                return candidate
        return None


def check_examples(pack: Pack) -> list[str]:
    """Vérifie les exemples écrits dans le pack ; renvoie la liste des écarts (vide = tout va bien)."""
    errors: list[str] = []
    for rec in pack.recognizers:
        matches, no_matches = pack.examples.get(rec.name, ((), ()))
        detector = RulesDetector([rec])
        if not matches:
            errors.append(f"{rec.name} : ajoutez au moins un exemple « match »")
        for ex in matches:
            found = [f.text for f in detector.detect(ex.text)]
            if ex.value not in found:
                errors.append(f"{rec.name} : « {ex.text} » devrait détecter « {ex.value} », trouvé {found}")
        for text in no_matches:
            found = [f.text for f in detector.detect(text)]
            if found:
                errors.append(f"{rec.name} : « {text} » ne devrait rien détecter, trouvé {found}")
    return errors
