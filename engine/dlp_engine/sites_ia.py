# SPDX-License-Identifier: AGPL-3.0-or-later
"""Profils des sites d'IA pour l'extension : sélecteurs CSS de la zone de saisie et du bouton d'envoi.

Les profils intégrés (sites_ia.yaml) peuvent être remplacés, site par site, par ceux d'un paquet
signé actif (dossier sites/ du paquet, fichier sites.yaml). Ainsi, quand un site d'IA change sa
page, PsikaLab publie un paquet signé et les postes se corrigent sans nouvelle version de
l'extension.

Les profils sont des données, jamais du code : uniquement des chaînes de sélecteurs CSS, en
nombre et longueur limités. Un profil invalide est refusé en entier.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

BUILTIN = Path(__file__).parent / "sites_ia.yaml"
HOTE = re.compile(r"^(?=.{1,120}$)[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")
MAX_SELECTEURS = 12
MAX_LONGUEUR = 200
CLES = {"editeur", "envoi"}


class ProfilError(ValueError):
    pass


def _selecteurs(hote: str, cle: str, valeur) -> list[str]:
    if valeur is None:
        return []
    if not isinstance(valeur, list) or len(valeur) > MAX_SELECTEURS:
        raise ProfilError(f"{hote}.{cle} : liste de {MAX_SELECTEURS} sélecteurs au plus attendue")
    propres = []
    for s in valeur:
        if not isinstance(s, str) or not s.strip() or len(s) > MAX_LONGUEUR or any(c in s for c in "{}<>\n"):
            raise ProfilError(f"{hote}.{cle} : sélecteur refusé : {s!r}")
        propres.append(s.strip())
    return propres


def valider(document: dict) -> dict:
    """Vérifie un document de profils et renvoie {version, sites: {hôte: {editeur, envoi}}}."""
    if not isinstance(document, dict) or not isinstance(document.get("sites"), dict):
        raise ProfilError("Document de profils sans section « sites ».")
    brut = document["sites"]
    sites: dict[str, dict] = {}
    for hote, profil in brut.items():
        if not isinstance(hote, str) or not HOTE.match(hote):
            raise ProfilError(f"Nom d'hôte refusé : {hote!r}")
        if not isinstance(profil, dict):
            raise ProfilError(f"{hote} : profil invalide")
        if "meme_que" in profil:
            continue
        inconnues = set(profil) - CLES
        if inconnues:
            raise ProfilError(f"{hote} : clés inconnues {sorted(inconnues)}")
        sites[hote] = {"editeur": _selecteurs(hote, "editeur", profil.get("editeur")),
                       "envoi": _selecteurs(hote, "envoi", profil.get("envoi"))}
    for hote, profil in brut.items():  # alias, résolus après coup
        if isinstance(profil, dict) and "meme_que" in profil:
            cible = profil["meme_que"]
            if cible not in sites:
                raise ProfilError(f"{hote} : « meme_que » désigne un site absent ({cible!r})")
            sites[hote] = dict(sites[cible])
    return {"version": str(document.get("version", "")), "sites": sites}


def _lire(chemin: Path) -> dict:
    return valider(yaml.safe_load(chemin.read_text(encoding="utf-8")) or {})


def charger(dossier_paquet: Path | None = None) -> dict:
    """Profils intégrés, remplacés site par site par ceux du paquet signé actif s'il en a.

    Renvoie {version, source, sites}. Un fichier de paquet invalide est ignoré (les profils
    intégrés restent valables) et signalé dans « erreur »."""
    profils = _lire(BUILTIN)
    resultat = {"version": profils["version"], "source": "integre", "sites": profils["sites"], "erreur": None}
    if dossier_paquet is None:
        from .layers.rules.packs import active_bundle_dir
        dossier_paquet = active_bundle_dir("sites")
    fichier = dossier_paquet / "sites.yaml" if dossier_paquet else None
    if fichier and fichier.is_file():
        try:
            du_paquet = _lire(fichier)
        except (ProfilError, yaml.YAMLError, OSError) as exc:
            resultat["erreur"] = f"Profils du paquet ignorés : {exc}"
        else:
            resultat["sites"] = {**profils["sites"], **du_paquet["sites"]}
            resultat["version"] = du_paquet["version"] or profils["version"]
            resultat["source"] = "paquet"
    return resultat
