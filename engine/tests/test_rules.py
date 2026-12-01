# SPDX-License-Identifier: AGPL-3.0-or-later
import pytest

from dlp_engine import Engine
from dlp_engine.layers.rules import RulesDetector
from dlp_engine.layers.rules import validators as v


@pytest.fixture(scope="module")
def engine() -> Engine:
    return Engine([RulesDetector()])


def types_and_texts(engine: Engine, text: str) -> list[tuple[str, str]]:
    return [(f.type, f.text) for f in engine.scan(text).findings]


def rib() -> str:
    key = v.rib_cemac_key("10005", "00001", "01234567891")
    return f"10005 00001 01234567891 {key}"


def test_rib_detected(engine):
    assert ("CM_RIB", rib()) in types_and_texts(engine, f"Mon RIB : {rib()} merci")


def test_rib_with_wrong_key_ignored(engine):
    good = rib()
    wrong_key = f"{(int(good[-2:]) + 1) % 100:02d}"
    assert types_and_texts(engine, f"RIB : {good[:-2]}{wrong_key}") == []


def test_iban_wins_over_inner_rib_and_trailing_word_excluded(engine):
    bban = rib().replace(" ", "")
    iban = "CM" + v.iban_check_digits("CM", bban) + bban
    spaced = " ".join(iban[i : i + 4] for i in range(0, len(iban), 4))
    found = types_and_texts(engine, f"IBAN {spaced} EUR")
    assert found == [("IBAN", spaced)]


@pytest.mark.parametrize(
    "phone",
    ["+237 677 12 34 56", "00237 699123456", "237699123456", "6 99 12 34 56", "655-12-34-56"],
)
def test_phone_formats(engine, phone):
    assert ("CM_PHONE", phone) in types_and_texts(engine, f"Appelle-moi au {phone} stp")


def test_phone_operator_hint(engine):
    finding = engine.scan("Tél : 699 12 34 56").findings[0]
    assert finding.detail["operator_hint"] == "Orange"


def test_order_number_is_not_a_phone(engine):
    assert types_and_texts(engine, "Votre commande n° 612345678 est expédiée") == []


def test_landline_like_number_not_mobile(engine):
    assert types_and_texts(engine, "Tél : 622 12 34 56") == []


def test_cni_requires_context(engine):
    assert ("CM_CNI", "112233445") in types_and_texts(engine, "CNI n° 112233445")
    assert types_and_texts(engine, "Lot 112233445 livré") == []


def test_niu_score_depends_on_context(engine):
    with_ctx = engine.scan("NIU : M051200012345A").findings[0]
    without = engine.scan("code M051200012345A").findings[0]
    assert with_ctx.type == without.type == "CM_NIU"
    assert with_ctx.score > without.score


def test_card(engine):
    assert ("CARD_NUMBER", "4111 1111 1111 1111") in types_and_texts(engine, "Carte Visa 4111 1111 1111 1111")


def test_email(engine):
    assert ("EMAIL", "a.ngono@mboa-distribution.cm") in types_and_texts(
        engine, "Écris à a.ngono@mboa-distribution.cm."
    )


@pytest.mark.parametrize(
    "text,amount",
    [
        ("Virer 2 500 000 FCFA demain", "2 500 000 FCFA"),
        ("montant de 150000 XAF", "150000 XAF"),
        ("un prêt de 2,5 millions FCFA", "2,5 millions FCFA"),
        ("Solde : FCFA 1 200 000", "FCFA 1 200 000"),
    ],
)
def test_amounts(engine, text, amount):
    assert ("AMOUNT", amount) in types_and_texts(engine, text)


@pytest.mark.parametrize(
    "text,secret",
    [
        ("export AWS_KEY=AKIAIOSFODNN7EXAMPLE", "AKIAIOSFODNN7EXAMPLE"),
        ("key = sk-ant-api03-abcdefghijklmnopqrstuvwxyz", "sk-ant-api03-abcdefghijklmnopqrstuvwxyz"),
        ("OPENAI=sk-proj-AbCdEfGhIjKlMnOpQrStUv123", "sk-proj-AbCdEfGhIjKlMnOpQrStUv123"),
        ("mot de passe : Ace@2026!x", "Ace@2026!x"),
        ("DB=postgres://admin:S3cret@10.0.0.5:5432/core", "postgres://admin:S3cret@10.0.0.5:5432/core"),
    ],
)
def test_secrets(engine, text, secret):
    assert ("SECRET", secret) in types_and_texts(engine, text)


def test_private_key_block(engine):
    text = "-----BEGIN RSA PRIVATE KEY-----\nMIIEow\n-----END RSA PRIVATE KEY-----"
    assert types_and_texts(engine, text) == [("SECRET", text)]


def test_clean_text_has_no_findings(engine):
    text = "Peux-tu résumer ce compte rendu de réunion sur la stratégie marketing 2027 ?"
    result = engine.scan(text)
    assert result.findings == []
    assert result.risk_score == 0.0
    assert result.max_severity is None
