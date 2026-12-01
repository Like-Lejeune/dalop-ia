# SPDX-License-Identifier: AGPL-3.0-or-later
"""Nombres écrits en lettres : « six neuf neuf, douze, trente-quatre » → « 699 12 34 ».

Un numéro dicté en toutes lettres échappe aux motifs de la couche 1. On construit donc une
« vue chiffrée » du texte où chaque suite d'au moins MIN_WORDS mots-nombres est remplacée par
ses chiffres, on y relance les règles, puis on ramène chaque détection aux positions du texte
d'origine. Le masquage couvre alors les mots eux-mêmes.

Langues : français et anglais, nombres de 0 à 99 (suffisant pour un numéro dicté par
groupes de chiffres). Les mots isolés (« deux enfants ») ne sont jamais convertis.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

MIN_WORDS = 4  # en dessous, ce n'est pas un numéro dicté

UNITS = {
    # français
    "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7,
    "huit": 8, "neuf": 9,
    # anglais
    "oh": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "seven": 7, "eight": 8, "nine": 9,
}
TEENS = {
    "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
TENS = {
    "vingt": 20, "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60,
    "septante": 70, "huitante": 80, "octante": 80, "nonante": 90,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
    "ninety": 90,
}
LINKERS = {"et", "and"}
NUMBER_WORDS = set(UNITS) | set(TEENS) | set(TENS)

_WORD = re.compile(r"[A-Za-zÀ-ÿ]+")
_GAP = re.compile(r"^[\s,;.\-–/]*$")  # ce qui peut séparer deux mots d'un même numéro


def _fold(word: str) -> str:
    decomposed = unicodedata.normalize("NFD", word.lower())
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


@dataclass
class _Piece:
    view_start: int
    view_end: int
    orig_start: int
    orig_end: int
    converted: bool


def _teen(words: list[str], i: int) -> tuple[int, int] | None:
    """10 à 19 à la position i (« dix-sept » compris) : (valeur, position suivante)."""
    if i >= len(words) or words[i] not in TEENS:
        return None
    if words[i] == "dix" and i + 1 < len(words) and words[i + 1] in ("sept", "huit", "neuf"):
        return 10 + UNITS[words[i + 1]], i + 2
    return TEENS[words[i]], i + 1


def _parse(words: list[str]) -> list[str]:
    """Mots-nombres → groupes de chiffres (« trente quatre » → « 34 », « six » → « 6 »)."""
    groups: list[str] = []
    i = 0
    while i < len(words):
        w = words[i]
        if w in LINKERS:
            i += 1
            continue
        # quatre-vingt(s) [-dix | -onze … | unité]
        if w == "quatre" and i + 1 < len(words) and words[i + 1] in ("vingt", "vingts"):
            value, i = 80, i + 2
            teen = _teen(words, i)
            if teen:
                value, i = value + teen[0], teen[1]
            elif i < len(words) and words[i] in UNITS and UNITS[words[i]] > 0:
                value, i = value + UNITS[words[i]], i + 1
            groups.append(str(value))
            continue
        if w in TENS:
            value, i = TENS[w], i + 1
            if i < len(words) and words[i] in LINKERS:
                i += 1
            teen = _teen(words, i) if value == 60 else None
            if teen:
                value, i = value + teen[0], teen[1]  # soixante-dix, soixante-dix-sept
            elif i < len(words) and words[i] in UNITS and UNITS[words[i]] > 0:
                value, i = value + UNITS[words[i]], i + 1
            groups.append(str(value))
            continue
        teen = _teen(words, i)
        if teen:
            groups.append(str(teen[0]))
            i = teen[1]
            continue
        if w in UNITS:
            groups.append(str(UNITS[w]))
        i += 1
    return groups


def _join_groups(groups: list[str]) -> str:
    parts: list[str] = []
    run = ""
    for g in groups:
        if len(g) == 1:
            run += g
            continue
        if run:
            parts.append(run)
            run = ""
        parts.append(g)
    if run:
        parts.append(run)
    return " ".join(parts)


def _runs(text: str) -> list[tuple[int, int, list[str]]]:
    """Suites de mots-nombres : (début, fin, mots normalisés)."""
    runs: list[tuple[int, int, list[str]]] = []
    current: list[tuple[int, int, str]] = []

    def close() -> None:
        numeric = [w for _, _, w in current if w not in LINKERS]
        if len(numeric) >= MIN_WORDS:
            # un lien (« et ») en fin de suite n'en fait pas partie
            while current and current[-1][2] in LINKERS:
                current.pop()
            runs.append((current[0][0], current[-1][1], [w for _, _, w in current]))
        current.clear()

    for m in _WORD.finditer(text):
        word = _fold(m.group())
        if word not in NUMBER_WORDS and word not in LINKERS:
            close()
            continue
        if current and not _GAP.match(text[current[-1][1]:m.start()]):
            close()
        if not current and word in LINKERS:
            continue
        current.append((m.start(), m.end(), word))
    close()
    return runs


class DigitView:
    """Le texte avec les numéros dictés réécrits en chiffres, et la table de correspondance."""

    def __init__(self, text: str, runs: list[tuple[int, int, list[str]]]):
        self.pieces: list[_Piece] = []
        parts: list[str] = []
        pos = view = 0
        for start, end, words in runs:
            if start > pos:
                parts.append(text[pos:start])
                self.pieces.append(_Piece(view, view + start - pos, pos, start, False))
                view += start - pos
            digits = _join_groups(_parse(words))
            parts.append(digits)
            self.pieces.append(_Piece(view, view + len(digits), start, end, True))
            view += len(digits)
            pos = end
        if pos < len(text):
            parts.append(text[pos:])
            self.pieces.append(_Piece(view, view + len(text) - pos, pos, len(text), False))
        self.text = "".join(parts)

    def to_original(self, start: int, end: int) -> tuple[int, int, bool] | None:
        """Positions dans la vue → positions d'origine ; None si rien de converti n'est touché."""
        first = next((p for p in self.pieces if p.view_start <= start < p.view_end), None)
        last = next((p for p in self.pieces if p.view_start < end <= p.view_end), None)
        if first is None or last is None:
            return None
        touched = any(p.converted and p.view_start < end and start < p.view_end for p in self.pieces)
        if not touched:
            return None
        o_start = first.orig_start if first.converted else first.orig_start + (start - first.view_start)
        o_end = last.orig_end if last.converted else last.orig_start + (end - last.view_start)
        return o_start, o_end, True


def digit_view(text: str) -> DigitView | None:
    """Vue chiffrée du texte, ou None s'il ne contient aucun numéro dicté en lettres."""
    runs = _runs(text)
    return DigitView(text, runs) if runs else None
