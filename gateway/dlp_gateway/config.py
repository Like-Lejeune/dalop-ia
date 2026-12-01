# SPDX-License-Identifier: AGPL-3.0-or-later
"""Configuration de la passerelle, lue dans les variables d'environnement."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _csv(value: str) -> frozenset[str]:
    return frozenset(v.strip().upper() for v in value.split(",") if v.strip())


@dataclass(frozen=True)
class Settings:
    #: URL des fournisseurs d'IA (modifiable pour Azure OpenAI, un proxy d'entreprise, etc.)
    openai_upstream: str = "https://api.openai.com"
    anthropic_upstream: str = "https://api.anthropic.com"
    #: enforce = bloque / masque ; monitor = laisse tout passer et journalise seulement
    mode: str = "enforce"
    #: Types qui bloquent la requête (les autres sont masqués)
    block_types: frozenset[str] = field(default_factory=lambda: frozenset({"SECRET"}))
    #: Score minimum pour qu'une détection déclenche une action
    min_score: float = 0.5
    #: Si le moteur échoue : closed = refuser la requête, open = la laisser passer
    fail_mode: str = "closed"
    #: Clé servant à pseudonymiser l'identifiant utilisateur dans les événements
    user_hash_key: str = ""
    upstream_timeout_s: float = 120.0
    #: Fichier des événements de sécurité (vide = sortie standard)
    events_file: str = ""
    #: Jeton partagé avec l'extension navigateur (vide = route navigateur désactivée)
    extension_token: str = ""
    #: Mode de l'extension : mask = remplace les données sensibles par des jetons avant l'envoi
    #: (défaut) ; observe = n'intervient pas, signale seulement
    browser_mode: str = "mask"
    #: Relais vers OpenAI / Anthropic (/openai, /anthropic). « off » sur une instance de
    #: démonstration publique : la passerelle ne sert alors qu'à l'extension et à la transparence.
    api_proxy: bool = True
    #: Extension, si la passerelle ne répond pas : open = le message part (essai), closed = bloqué
    browser_fail_mode: str = "open"
    #: Nom de l'organisation et contact affichés sur l'écran de transparence
    org_name: str = ""
    privacy_contact: str = ""

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        return cls(
            openai_upstream=env.get("DLP_OPENAI_UPSTREAM", cls.openai_upstream).rstrip("/"),
            anthropic_upstream=env.get("DLP_ANTHROPIC_UPSTREAM", cls.anthropic_upstream).rstrip("/"),
            mode=env.get("DLP_MODE", cls.mode),
            block_types=_csv(env.get("DLP_BLOCK_TYPES", "SECRET")),
            min_score=float(env.get("DLP_MIN_SCORE", cls.min_score)),
            fail_mode=env.get("DLP_FAIL_MODE", cls.fail_mode),
            user_hash_key=env.get("DLP_USER_HASH_KEY", ""),
            upstream_timeout_s=float(env.get("DLP_UPSTREAM_TIMEOUT_S", cls.upstream_timeout_s)),
            events_file=env.get("DLP_EVENTS_FILE", ""),
            extension_token=env.get("DLP_EXTENSION_TOKEN", ""),
            browser_mode=_browser_mode(env.get("DLP_BROWSER_MODE", cls.browser_mode)),
            api_proxy=_choice("DLP_API_PROXY", env.get("DLP_API_PROXY", "on"), ("on", "off")) == "on",
            browser_fail_mode=_choice("DLP_BROWSER_FAIL_MODE", env.get("DLP_BROWSER_FAIL_MODE", "open"),
                                      ("open", "closed")),
            org_name=env.get("DLP_ORG_NAME", "").strip(),
            privacy_contact=env.get("DLP_PRIVACY_CONTACT", "").strip(),
        )


def _browser_mode(value: str) -> str:
    value = (value or "").strip().lower() or "mask"
    if value not in ("mask", "observe"):
        raise ValueError(f"DLP_BROWSER_MODE doit valoir « mask » ou « observe » (reçu « {value} »)")
    return value


def _choice(name: str, value: str, allowed: tuple[str, ...]) -> str:
    value = (value or "").strip().lower() or allowed[0]
    if value not in allowed:
        raise ValueError(f"{name} doit valoir {' ou '.join(allowed)} (reçu « {value} »)")
    return value
