# SPDX-License-Identifier: AGPL-3.0-or-later
from dlp_engine.layers.rules import validators as v


def make_rib(bank="10005", branch="00001", account="01234567891") -> str:
    return bank + branch + account + v.rib_cemac_key(bank, branch, account)


def make_iban(rib: str, country: str = "CM") -> str:
    return country + v.iban_check_digits(country, rib) + rib


def test_luhn():
    assert v.luhn_valid("4111 1111 1111 1111")
    assert not v.luhn_valid("4111 1111 1111 1112")
    assert v.luhn_check_digit("411111111111111") == "1"


def test_card_requires_known_network_prefix():
    assert v.card_number_valid("4111-1111-1111-1111")
    # Luhn valide mais préfixe 9 : pas une carte bancaire
    number = "91234567890123" + v.luhn_check_digit("91234567890123")
    assert v.luhn_valid(number)
    assert not v.card_number_valid(number)


def test_rib_key_roundtrip():
    rib = make_rib()
    assert len(rib) == 23
    assert v.rib_cemac_valid(rib)
    assert v.rib_cemac_valid(f"{rib[:5]} {rib[5:10]} {rib[10:21]} {rib[21:]}")
    wrong_key = rib[:-2] + f"{(int(rib[-2:]) + 1) % 100:02d}"
    assert not v.rib_cemac_valid(wrong_key)


def test_rib_with_letters_in_account():
    rib = make_rib(account="0012345A678")
    assert v.rib_cemac_valid(rib)


def test_iban_cemac():
    iban = make_iban(make_rib())
    assert len(iban) == 27
    assert v.iban_valid(iban)
    assert v.iban_valid(" ".join(iban[i : i + 4] for i in range(0, 27, 4)))


def test_iban_rejects_bad_checksum_and_length():
    iban = make_iban(make_rib())
    tampered = iban[:10] + ("1" if iban[10] != "1" else "2") + iban[11:]
    assert not v.iban_valid(tampered)
    assert not v.iban_valid(iban[:-1])


def test_iban_cemac_requires_valid_inner_rib():
    # Checksum IBAN correct, mais clé RIB interne fausse -> rejeté pour un pays CEMAC.
    bad_rib = make_rib()[:-2] + "00"
    if not v.rib_cemac_valid(bad_rib):
        assert not v.iban_valid(make_iban(bad_rib))


def test_iban_foreign():
    assert v.iban_valid("FR76 3000 6000 0112 3456 7890 189")
    assert v.iban_valid("DE89 3704 0044 0532 0130 00")
