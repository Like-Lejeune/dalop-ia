# SPDX-License-Identifier: AGPL-3.0-or-later
"""Validations mathématiques des identifiants (couche 1).

Une regex seule produit des faux positifs ; ces fonctions vérifient qu'un
candidat est réellement un numéro valide avant de le signaler.
"""

from __future__ import annotations

import re

_NON_ALNUM = re.compile(r"[^0-9A-Za-z]")

# Longueur officielle de l'IBAN par pays. Zone CEMAC en premier.
IBAN_LENGTHS: dict[str, int] = {
    # CEMAC
    "CM": 27, "GA": 27, "CG": 27, "TD": 27, "CF": 27, "GQ": 27,
    # UEMOA
    "CI": 28, "SN": 28, "BJ": 28, "BF": 28, "ML": 28, "NE": 28, "TG": 28, "GW": 25,
    # Partenaires fréquents
    "FR": 27, "BE": 16, "DE": 22, "ES": 24, "IT": 27, "CH": 21, "GB": 22,
    "LU": 20, "NL": 18, "PT": 25, "MA": 28, "TN": 24, "DZ": 26,
}
CEMAC_COUNTRIES = {"CM", "GA", "CG", "TD", "CF", "GQ"}

# Conversion des lettres pour la clé RIB (même table que le RIB français).
_RIB_LETTERS = {
    **dict.fromkeys("AJ", "1"), **dict.fromkeys("BKS", "2"), **dict.fromkeys("CLT", "3"),
    **dict.fromkeys("DMU", "4"), **dict.fromkeys("ENV", "5"), **dict.fromkeys("FOW", "6"),
    **dict.fromkeys("GPX", "7"), **dict.fromkeys("HQY", "8"), **dict.fromkeys("IRZ", "9"),
}


def compact(value: str) -> str:
    """Retire espaces, tirets, points... et met en majuscules."""
    return _NON_ALNUM.sub("", value).upper()


def luhn_valid(number: str) -> bool:
    digits = compact(number)
    if not digits.isdigit() or not 12 <= len(digits) <= 19:
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def luhn_check_digit(partial: str) -> str:
    """Chiffre à ajouter à `partial` pour obtenir un numéro Luhn valide."""
    for d in "0123456789":
        if luhn_valid(partial + d):
            return d
    raise ValueError("numéro partiel invalide")


def card_number_valid(number: str) -> bool:
    digits = compact(number)
    if not luhn_valid(digits) or not 13 <= len(digits) <= 19:
        return False
    # Préfixes des grands réseaux : Visa 4, Mastercard 51-55 / 22-27, Amex 34/37,
    # Discover / UnionPay 6, JCB / Diners 3.
    return digits[0] in "23456"


def _iban_numeric(iban: str) -> int:
    rearranged = iban[4:] + iban[:4]
    return int("".join(str(int(ch, 36)) for ch in rearranged))


def iban_valid(value: str) -> bool:
    iban = compact(value)
    if len(iban) < 15 or len(iban) > 34:
        return False
    country = iban[:2]
    if not country.isalpha() or not iban[2:4].isdigit():
        return False
    expected = IBAN_LENGTHS.get(country)
    if expected is not None and len(iban) != expected:
        return False
    if country in CEMAC_COUNTRIES and not rib_cemac_valid(iban[4:]):
        return False
    return _iban_numeric(iban) % 97 == 1


def iban_check_digits(country: str, bban: str) -> str:
    """Calcule les deux chiffres de contrôle d'un IBAN."""
    provisional = compact(country + "00" + bban)
    remainder = _iban_numeric(provisional) % 97
    return f"{98 - remainder:02d}"


def _rib_to_digits(value: str) -> str:
    return "".join(_RIB_LETTERS.get(ch, ch) for ch in value.upper())


def rib_cemac_key(bank: str, branch: str, account: str) -> str:
    """Clé RIB sur le modèle français : 97 - ((89*banque + 15*guichet + 3*compte) mod 97).

    HYPOTHÈSE À CONFIRMER sur des RIB réels de la zone CEMAC.
    """
    b = int(_rib_to_digits(bank))
    g = int(_rib_to_digits(branch))
    c = int(_rib_to_digits(account))
    return f"{97 - ((89 * b + 15 * g + 3 * c) % 97):02d}"


def rib_cemac_valid(value: str) -> bool:
    """RIB CEMAC : banque (5) + guichet (5) + compte (11) + clé (2) = 23 caractères."""
    rib = compact(value)
    if len(rib) != 23:
        return False
    bank, branch, account, key = rib[:5], rib[5:10], rib[10:21], rib[21:]
    if not (bank.isdigit() and branch.isdigit() and key.isdigit()):
        return False
    if not account.isalnum():
        return False
    return rib_cemac_key(bank, branch, account) == key


# --------------------------------------------------------------------------- #
# Téléphones camerounais (mobile money)
# --------------------------------------------------------------------------- #
# Préfixes mobiles par opérateur : indicatifs, À VALIDER et à tenir à jour.
OPERATOR_PREFIXES = {
    "MTN": ("650", "651", "652", "653", "654", "67", "680", "681", "682", "683"),
    "Orange": ("655", "656", "657", "658", "659", "69", "685", "686", "687", "688", "689"),
    "Nexttel": ("66",),
}


def _phone_national(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if digits.startswith("00237"):
        digits = digits[5:]
    elif digits.startswith("237") and len(digits) == 12:
        digits = digits[3:]
    return digits


def cm_mobile_valid(value: str) -> bool:
    digits = _phone_national(value)
    return len(digits) == 9 and digits[0] == "6" and digits[1] in "56789"


def cm_mobile_operator(value: str) -> dict:
    digits = _phone_national(value)
    for operator, prefixes in OPERATOR_PREFIXES.items():
        if digits.startswith(prefixes):
            return {"operator_hint": operator}
    return {}


# Fonctions utilisables par leur nom dans les packs de règles (champs `validator` et `detail`).
VALIDATORS = {
    "rib_cemac": rib_cemac_valid,
    "iban": iban_valid,
    "card_number": card_number_valid,
    "luhn": luhn_valid,
    "cm_mobile": cm_mobile_valid,
}
DETAILS = {
    "cm_mobile_operator": cm_mobile_operator,
}
