# SPDX-License-Identifier: AGPL-3.0-or-later
"""Génère un corpus annoté de textes camerounais fictifs.

Usage (depuis la racine du dépôt) :
    python -m ml.synthetic.generate --n 5000 --seed 42 --out-dir data/synth

Sortie : train.jsonl, val.jsonl, test.jsonl (80/10/10) + stats.json.
Chaque ligne : {"id", "lang", "category", "text", "spans": [{"start", "end", "type"}]}.
Les positions des spans sont connues par construction : aucune annotation manuelle.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter
from pathlib import Path
from typing import Callable

from . import values as val
from .templates import TEMPLATES, Template

SLOT_RE = re.compile(r"\{([A-Z_]+)(?::(\w+))?\}")


class Context:
    """Valeurs déjà tirées pour le texte en cours (pour réutiliser une même personne)."""

    def __init__(self, rng: random.Random):
        self.rng = rng
        self.people: dict[str, tuple[str, str, str]] = {}  # clé -> (prénom, nom, forme affichée)

    def person(self, key: str | None) -> tuple[str, str, str]:
        if key and key in self.people:
            return self.people[key]
        first, last = val.person_names(self.rng)
        entry = (first, last, val.person(self.rng, first, last))
        if key:
            self.people[key] = entry
        return entry


# Slot -> (type annoté ou None pour un piège, fonction de génération)
SLOTS: dict[str, tuple[str | None, Callable[[Context, str | None], str]]] = {
    "PERSON": ("PERSON", lambda c, k: c.person(k)[2]),
    "EMAIL": ("EMAIL", lambda c, k: val.email(c.rng, *c.person(k)[:2])),
    "ORGANIZATION": ("ORGANIZATION", lambda c, k: val.organization(c.rng)),
    "ADDRESS": ("ADDRESS", lambda c, k: val.address(c.rng)),
    "CM_PHONE": ("CM_PHONE", lambda c, k: val.phone(c.rng)),
    "CM_RIB": ("CM_RIB", lambda c, k: val.rib(c.rng)),
    "IBAN": ("IBAN", lambda c, k: val.iban(c.rng)),
    "CARD_NUMBER": ("CARD_NUMBER", lambda c, k: val.card(c.rng)),
    "CM_NIU": ("CM_NIU", lambda c, k: val.niu(c.rng)),
    "CM_CNI": ("CM_CNI", lambda c, k: val.cni(c.rng)),
    "AMOUNT": ("AMOUNT", lambda c, k: val.amount(c.rng)),
    "SECRET": ("SECRET", lambda c, k: val.secret(c.rng)),
    "PASSWORD": ("SECRET", lambda c, k: val.password(c.rng)),
    # Pièges : ressemblent à des données sensibles mais n'en sont pas.
    "INVOICE": (None, lambda c, k: val.invoice(c.rng)),
    "ORDER": (None, lambda c, k: val.order_number(c.rng)),
    "PRODUCT": (None, lambda c, k: val.product_code(c.rng)),
    "DATE": (None, lambda c, k: val.date(c.rng)),
    "QTY": (None, lambda c, k: val.quantity(c.rng)),
}


def render(template: Template, rng: random.Random) -> tuple[str, list[dict]]:
    ctx = Context(rng)
    parts: list[str] = []
    spans: list[dict] = []
    cursor = 0
    length = 0
    for match in SLOT_RE.finditer(template.text):
        literal = template.text[cursor : match.start()]
        parts.append(literal)
        length += len(literal)
        slot, key = match.group(1), match.group(2)
        if slot not in SLOTS:
            raise KeyError(f"slot inconnu : {slot}")
        label, make = SLOTS[slot]
        value = make(ctx, key)
        if label is not None:
            spans.append({"start": length, "end": length + len(value), "type": label})
        parts.append(value)
        length += len(value)
        cursor = match.end()
    parts.append(template.text[cursor:])
    return "".join(parts), spans


def generate(n: int, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    weights = [t.weight for t in TEMPLATES]
    docs = []
    for i in range(n):
        template = rng.choices(TEMPLATES, weights=weights)[0]
        text, spans = render(template, rng)
        docs.append({
            "id": f"synth-{seed}-{i:06d}",
            "lang": template.lang,
            "category": template.category,
            "text": text,
            "spans": spans,
        })
    return docs


def split(docs: list[dict], ratios=(0.8, 0.1, 0.1)) -> dict[str, list[dict]]:
    n = len(docs)
    a = int(n * ratios[0])
    b = a + int(n * ratios[1])
    return {"train": docs[:a], "val": docs[a:b], "test": docs[b:]}


def stats(docs: list[dict]) -> dict:
    return {
        "documents": len(docs),
        "by_category": dict(Counter(d["category"] for d in docs).most_common()),
        "by_lang": dict(Counter(d["lang"] for d in docs).most_common()),
        "spans_by_type": dict(Counter(s["type"] for d in docs for s in d["spans"]).most_common()),
        "documents_without_spans": sum(1 for d in docs if not d["spans"]),
    }


def write_jsonl(path: Path, docs: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as fh:
        for doc in docs:
            fh.write(json.dumps(doc, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--n", type=int, default=5000, help="nombre de textes")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("data/synth"))
    args = parser.parse_args(argv)

    docs = generate(args.n, args.seed)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name, part in split(docs).items():
        write_jsonl(args.out_dir / f"{name}.jsonl", part)
    summary = stats(docs)
    (args.out_dir / "stats.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Corpus écrit dans {args.out_dir}")


if __name__ == "__main__":
    main()
