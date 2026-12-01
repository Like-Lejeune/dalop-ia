# SPDX-License-Identifier: AGPL-3.0-or-later
import random

import pytest

from dlp_engine.layers.rules import validators as v
from ml.synthetic import values as val
from ml.synthetic.generate import SLOT_RE, SLOTS, generate, render, split, stats
from ml.synthetic.templates import TEMPLATES


def test_every_template_slot_is_known():
    for template in TEMPLATES:
        for match in SLOT_RE.finditer(template.text):
            assert match.group(1) in SLOTS, template.text


def test_generation_is_deterministic():
    assert generate(50, seed=7) == generate(50, seed=7)
    assert generate(50, seed=7) != generate(50, seed=8)


def test_spans_point_to_non_empty_values():
    for doc in generate(300, seed=1):
        for span in doc["spans"]:
            value = doc["text"][span["start"] : span["end"]]
            assert value.strip() == value and value, (doc["text"], span)


def test_spans_do_not_overlap():
    for doc in generate(300, seed=2):
        spans = sorted(doc["spans"], key=lambda s: s["start"])
        for a, b in zip(spans, spans[1:]):
            assert a["end"] <= b["start"]


@pytest.mark.parametrize("seed", range(5))
def test_banking_values_are_valid(seed):
    rng = random.Random(seed)
    for _ in range(50):
        assert v.rib_cemac_valid(val.rib(rng))
        assert v.iban_valid(val.iban(rng))
        assert v.card_number_valid(val.card(rng))


def test_same_key_reuses_same_person():
    from ml.synthetic.templates import Template

    text, spans = render(Template("{PERSON:p1} / {PERSON:p1} / {EMAIL:p1}", "fr", "test"), random.Random(3))
    first = text[spans[0]["start"] : spans[0]["end"]]
    second = text[spans[1]["start"] : spans[1]["end"]]
    assert first == second


def test_traps_have_no_spans_and_split_sizes():
    docs = generate(1000, seed=4)
    assert all(not d["spans"] for d in docs if d["category"] == "piege")
    parts = split(docs)
    assert [len(parts[k]) for k in ("train", "val", "test")] == [800, 100, 100]
    assert stats(docs)["documents"] == 1000
