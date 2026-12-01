# SPDX-License-Identifier: AGPL-3.0-or-later
import pytest

from dlp_engine import Engine
from dlp_engine.spelled import digit_view


@pytest.mark.parametrize("text, digits", [
    ("six neuf neuf, douze, trente-quatre, cinquante-six", "699 12 34 56"),
    ("six nine nine twelve thirty four fifty six", "699 12 34 56"),
    ("soixante-dix-sept quatre-vingt-onze vingt et un dix-neuf", "77 91 21 19"),
    ("zéro deux trois quatre", "0234"),
])
def test_digit_view(text, digits):
    assert digit_view(text).text == digits


def test_short_runs_are_left_alone():
    assert digit_view("J'ai deux enfants et trois chiens") is None
    assert digit_view("un deux trois") is None


@pytest.mark.parametrize("text, masked", [
    ("Mon numéro c'est six neuf neuf, douze, trente-quatre, cinquante-six, merci",
     "Mon numéro c'est [TELEPHONE_1], merci"),
    ("call me on six nine nine twelve thirty four fifty six", "call me on [TELEPHONE_1]"),
])
def test_spelled_phone_is_masked(text, masked):
    result = Engine().scan(text, with_redaction=True)
    assert result.redaction.text == masked
    assert result.findings[0].detail.get("spelled") is True


def test_digits_and_words_together_are_not_duplicated():
    text = "Appelle le 699 12 34 56 ou le six cinq zéro, onze, vingt-deux, trente-trois"
    found = Engine().scan(text).findings
    assert [f.type for f in found] == ["CM_PHONE", "CM_PHONE"]
    assert found[0].text == "699 12 34 56" and found[1].text.startswith("six cinq")
