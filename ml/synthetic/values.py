# SPDX-License-Identifier: AGPL-3.0-or-later
"""Générateurs de valeurs fictives mais valides (clés RIB, IBAN, Luhn correctes)."""

from __future__ import annotations

import random
import string
import unicodedata

from dlp_engine.layers.rules import validators as v

from . import cm_data as d


def _ascii(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def _digits(rng: random.Random, n: int) -> str:
    return "".join(rng.choice(string.digits) for _ in range(n))


# ------------------------------- Personnes --------------------------------- #

def person_names(rng: random.Random) -> tuple[str, str]:
    pool = rng.choices(
        [d.FIRST_NAMES_FR, d.FIRST_NAMES_EN, d.FIRST_NAMES_NORTH], weights=[6, 2, 2]
    )[0]
    return rng.choice(pool), rng.choice(d.SURNAMES)


def person(rng: random.Random, first: str, last: str) -> str:
    style = rng.random()
    if style < 0.45:
        return f"{first} {last}"
    if style < 0.65:
        return f"{last} {first}"
    if style < 0.8:
        return f"{last.upper()} {first}"
    second = rng.choice(d.SURNAMES)
    return f"{first} {last} {second}"


def email(rng: random.Random, first: str | None = None, last: str | None = None, org_domain: str | None = None) -> str:
    if first is None or last is None:
        first, last = person_names(rng)
    f, l = _ascii(first).lower().replace(" ", ""), _ascii(last).lower().replace(" ", "")
    local = rng.choice([f"{f}.{l}", f"{f[0]}.{l}", f"{l}{f[0]}", f"{f}{l}{rng.randint(1, 99)}", f"{l}.{f}"])
    domain = org_domain or rng.choice(d.EMAIL_DOMAINS_PERSONAL)
    return f"{local}@{domain}"


def organization(rng: random.Random) -> str:
    parts = [rng.choice(d.ORG_PREFIXES) if rng.random() < 0.4 else "", rng.choice(d.ORG_ROOTS),
             rng.choice(d.ORG_SUFFIXES)]
    return " ".join(p for p in parts if p)


def org_domain(org: str) -> str:
    root = next((r for r in d.ORG_ROOTS if r in org), org)
    return _ascii(root).lower().replace(" ", "-") + ".cm"


def address(rng: random.Random) -> str:
    city = rng.choice(list(d.CITIES))
    district = rng.choice(d.CITIES[city])
    style = rng.random()
    if style < 0.3:
        return f"{district}, {city}"
    if style < 0.5:
        return f"BP {rng.randint(100, 9999)} {city}"
    if style < 0.75:
        return f"quartier {district}, derrière {rng.choice(d.LANDMARKS)}, {city}"
    return f"Rue {rng.randint(1, 3000)}, {district}, {city}"


# ------------------------------- Banque ------------------------------------ #

def rib_compact(rng: random.Random) -> str:
    bank, branch = rng.choice(d.BANK_CODES), _digits(rng, 5)
    account = _digits(rng, 11)
    return bank + branch + account + v.rib_cemac_key(bank, branch, account)


def format_rib(rib: str, rng: random.Random) -> str:
    if rng.random() < 0.7:
        return f"{rib[:5]} {rib[5:10]} {rib[10:21]} {rib[21:]}"
    return rib


def rib(rng: random.Random) -> str:
    return format_rib(rib_compact(rng), rng)


def iban(rng: random.Random) -> str:
    bban = rib_compact(rng)
    value = "CM" + v.iban_check_digits("CM", bban) + bban
    if rng.random() < 0.7:
        return " ".join(value[i : i + 4] for i in range(0, len(value), 4))
    return value


def card(rng: random.Random) -> str:
    prefix = rng.choice(["4", "51", "52", "53", "54", "55"])
    partial = prefix + _digits(rng, 15 - len(prefix))
    number = partial + v.luhn_check_digit(partial)
    sep = rng.choice([" ", " ", "-", ""])
    return sep.join(number[i : i + 4] for i in range(0, 16, 4))


def amount(rng: random.Random) -> str:
    value = rng.choice([rng.randint(5, 999) * 1000, rng.randint(1, 500) * 50_000, rng.randint(1, 99) * 1_000_000])
    style = rng.random()
    if style < 0.15 and value >= 1_000_000 and value % 100_000 == 0:
        millions = value / 1_000_000
        text = f"{millions:g}".replace(".", ",")
        return f"{text} millions FCFA" if millions > 1 else f"{text} million FCFA"
    grouped = f"{value:,}".replace(",", rng.choice([" ", " ", "."]))
    if style < 0.6:
        return f"{grouped} FCFA"
    if style < 0.75:
        return f"{grouped} XAF"
    if style < 0.85:
        return f"FCFA {grouped}"
    return f"{value} FCFA"


# ------------------------------- Identité ---------------------------------- #

def phone(rng: random.Random) -> str:
    prefix = rng.choice(["67", "69", "650", "651", "655", "656", "659", "680", "681", "685", "686"])
    national = prefix + _digits(rng, 9 - len(prefix))
    style = rng.random()
    if style < 0.3:
        return f"+237 {national[:3]} {national[3:5]} {national[5:7]} {national[7:]}"
    if style < 0.5:
        return national
    if style < 0.65:
        return f"{national[0]} {national[1:3]} {national[3:5]} {national[5:7]} {national[7:]}"
    if style < 0.8:
        return f"+237{national}"
    if style < 0.9:
        return f"00237 {national}"
    return f"{national[:3]}-{national[3:5]}-{national[5:7]}-{national[7:]}"


def niu(rng: random.Random) -> str:
    return rng.choice("MP") + _digits(rng, 12) + rng.choice(string.ascii_uppercase)


def cni(rng: random.Random) -> str:
    return str(rng.randint(1, 9)) + _digits(rng, rng.choice([8, 9]))


def secret(rng: random.Random) -> str:
    alnum = string.ascii_letters + string.digits
    kind = rng.random()
    if kind < 0.25:
        return "sk-proj-" + "".join(rng.choice(alnum) for _ in range(32))
    if kind < 0.45:
        return "sk-ant-api03-" + "".join(rng.choice(alnum + "_-") for _ in range(40))
    if kind < 0.65:
        return "AKIA" + "".join(rng.choice(string.ascii_uppercase + string.digits) for _ in range(16))
    if kind < 0.8:
        return "ghp_" + "".join(rng.choice(alnum) for _ in range(36))
    user = rng.choice(["admin", "app", "core", "sa", "root"])
    pwd = "".join(rng.choice(alnum) for _ in range(10))
    return f"postgres://{user}:{pwd}@10.{rng.randint(0, 255)}.{rng.randint(0, 255)}.{rng.randint(1, 254)}:5432/{rng.choice(['core', 'prod', 'crm'])}"


def password(rng: random.Random) -> str:
    word = rng.choice(["Ace", "Mboa", "Kmer", "Yaounde", "Douala", "Lion", "Sanaga"])
    return f"{word}{rng.choice('@#!$')}{rng.randint(2020, 2027)}{rng.choice(['', '!', 'x', '*'])}"


# ------------------------- Pièges (non sensibles) -------------------------- #

def invoice(rng: random.Random) -> str:
    return f"FAC-{rng.randint(2024, 2027)}-{rng.randint(1, 99999):05d}"


def order_number(rng: random.Random) -> str:
    # Ressemble volontairement à un numéro de téléphone (9 chiffres commençant par 6).
    return "6" + rng.choice("56789") + _digits(rng, 7)


def product_code(rng: random.Random) -> str:
    return f"{rng.choice(['REF', 'SKU', 'ART'])}-{_digits(rng, 6)}"


def date(rng: random.Random) -> str:
    return f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{rng.randint(2025, 2027)}"


def quantity(rng: random.Random) -> str:
    return str(rng.randint(2, 500))
