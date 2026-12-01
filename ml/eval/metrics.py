# SPDX-License-Identifier: AGPL-3.0-or-later
"""Calcul des métriques : précision, rappel, F1 par type, et décision au niveau document."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    type: str

    def overlaps(self, other: "Span") -> bool:
        return self.start < other.end and other.start < self.end


@dataclass
class Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0


@dataclass
class DocLevel:
    """Décision DLP : le document contient-il au moins une donnée sensible ?"""

    sensitive_flagged: int = 0
    sensitive_missed: int = 0
    clean_flagged: int = 0  # fausse alerte sur un texte sans donnée sensible
    clean_passed: int = 0

    @property
    def recall(self) -> float:
        total = self.sensitive_flagged + self.sensitive_missed
        return self.sensitive_flagged / total if total else 0.0

    @property
    def false_alarm_rate(self) -> float:
        total = self.clean_flagged + self.clean_passed
        return self.clean_flagged / total if total else 0.0


@dataclass
class Report:
    per_type: dict[str, Counts] = field(default_factory=lambda: defaultdict(Counts))
    doc_level: DocLevel = field(default_factory=DocLevel)
    covered_types: frozenset[str] = frozenset()

    @property
    def micro(self) -> Counts:
        total = Counts()
        for t, c in self.per_type.items():
            if t in self.covered_types:
                total.tp += c.tp
                total.fp += c.fp
                total.fn += c.fn
        return total


def match_spans(gold: Iterable[Span], pred: Iterable[Span], mode: str = "exact") -> dict[str, Counts]:
    """Appariement glouton un-pour-un, par type. `mode` = exact | overlap."""
    counts: dict[str, Counts] = defaultdict(Counts)
    remaining = list(gold)
    for p in sorted(pred, key=lambda s: (s.start, s.end)):
        hit = None
        for g in remaining:
            if g.type != p.type:
                continue
            if (mode == "exact" and g.start == p.start and g.end == p.end) or (mode == "overlap" and g.overlaps(p)):
                hit = g
                break
        if hit is not None:
            remaining.remove(hit)
            counts[p.type].tp += 1
        else:
            counts[p.type].fp += 1
    for g in remaining:
        counts[g.type].fn += 1
    return counts


def accumulate(report: Report, gold: list[Span], pred: list[Span], mode: str) -> None:
    covered = report.covered_types
    gold_cov = [g for g in gold if g.type in covered]
    for t, c in match_spans(gold_cov, pred, mode).items():
        acc = report.per_type[t]
        acc.tp += c.tp
        acc.fp += c.fp
        acc.fn += c.fn
    # Types que le détecteur ne sait pas trouver : comptés à part, sans pénaliser la micro-moyenne.
    for g in gold:
        if g.type not in covered:
            report.per_type[g.type].fn += 1

    # Niveau document : tout type compte, y compris ceux que le détecteur ne couvre pas,
    # car c'est la question réelle (« ce texte doit-il être arrêté ? »).
    sensitive = bool(gold)
    flagged = bool(pred)
    dl = report.doc_level
    if sensitive and flagged:
        dl.sensitive_flagged += 1
    elif sensitive:
        dl.sensitive_missed += 1
    elif flagged:
        dl.clean_flagged += 1
    else:
        dl.clean_passed += 1


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = (len(ordered) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)
