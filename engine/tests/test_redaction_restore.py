# SPDX-License-Identifier: AGPL-3.0-or-later
"""Restauration des jetons dans les réponses, y compris leurs variantes courantes."""

import pytest

from dlp_engine.redaction import restore

MAP = {"[TELEPHONE_1]": "699 12 34 56", "[TELEPHONE_10]": "677 00 00 00", "[RIB_1]": "10005 00001 01234567891 88",
       "[NUMERO_CARTE_1]": "4111 1111 1111 1111"}


@pytest.mark.parametrize("text, expected", [
    ("Appelez le [TELEPHONE_1].", "Appelez le 699 12 34 56."),
    ("Appelez le [Téléphone_1].", "Appelez le 699 12 34 56."),
    ("Appelez le [telephone_1].", "Appelez le 699 12 34 56."),
    ("Appelez le [TELEPHONE 1].", "Appelez le 699 12 34 56."),
    ("Appelez le [ TELEPHONE_1 ].", "Appelez le 699 12 34 56."),
    ("Appelez le TELEPHONE_1 demain.", "Appelez le 699 12 34 56 demain."),
    ("Le [TELEPHONE_10] et le [TELEPHONE_1].", "Le 677 00 00 00 et le 699 12 34 56."),
    ("Carte [NUMERO CARTE 1].", "Carte 4111 1111 1111 1111."),
    ("Le mot TELEPHONE_1X n'est pas un jeton.", "Le mot TELEPHONE_1X n'est pas un jeton."),
    ("Rien à restaurer [NOTE_1].", "Rien à restaurer [NOTE_1]."),
])
def test_restore_variants(text, expected):
    assert restore(text, MAP) == expected
