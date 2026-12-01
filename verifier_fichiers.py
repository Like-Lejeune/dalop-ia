#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Vérifie que les fichiers du projet correspondent à la dernière livraison.

    python verifier_fichiers.py            compare le dossier à MANIFESTE.sha256
    python verifier_fichiers.py --generer  réécrit le manifeste (à faire avant chaque livraison)

Le manifeste liste l'empreinte SHA-256 de chaque fichier livré. Un fichier « différent » est
une ancienne version (ou une modification locale) ; un fichier « manquant » n'a pas été rangé.
Les fichiers propres à votre installation (.env, sauvegardes, environnements Python) sont ignorés.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
MANIFESTE = RACINE / "MANIFESTE.sha256"
IGNORES_DOSSIERS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".run",
                    "a_ranger", "build", "dist", "certificats"}
IGNORES_FICHIERS = {".env", ".env.production", "MANIFESTE.sha256", "sauvegarde.log"}
IGNORES_SUFFIXES = (".pyc", ".egg-info", ".crx", ".pem", ".reg", ".key", ".dalop")


def empreinte(chemin: Path) -> str:
    """SHA-256 du contenu, fins de ligne Windows ramenées à « \\n » (git peut les convertir)."""
    data = chemin.read_bytes()
    if b"\0" not in data[:8000]:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def fichiers_du_projet() -> list[Path]:
    out = []
    for p in sorted(RACINE.rglob("*")):
        rel = p.relative_to(RACINE)
        if not p.is_file() or any(part in IGNORES_DOSSIERS or part.endswith(".egg-info") for part in rel.parts):
            continue
        if p.name in IGNORES_FICHIERS or p.name.endswith(IGNORES_SUFFIXES):
            continue
        if rel.parts[:2] == ("deploy", "local") and p.suffix == ".yaml":
            continue  # packs internes de l'organisation
        if rel.parts[:2] in (("vps", "regles"), ("deploy", "serveur")) and p.suffix == ".yaml":
            continue
        out.append(p)
    return out


def lire_manifeste() -> dict[str, str]:
    attendu = {}
    for ligne in MANIFESTE.read_text(encoding="utf-8").splitlines():
        if ligne.strip() and not ligne.startswith("#"):
            h, chemin = ligne.split(None, 1)
            attendu[chemin.strip()] = h
    return attendu


def generer() -> int:
    lignes = [f"{empreinte(p)}  {p.relative_to(RACINE).as_posix()}" for p in fichiers_du_projet()]
    MANIFESTE.write_text("# DaLoP IA — empreintes des fichiers livrés (python verifier_fichiers.py)\n"
                         + "\n".join(lignes) + "\n", encoding="utf-8")
    print(f"Manifeste écrit : {len(lignes)} fichiers.")
    return 0


def verifier() -> int:
    if not MANIFESTE.exists():
        print("MANIFESTE.sha256 introuvable : placez-le à la racine du projet.")
        return 1
    attendu = lire_manifeste()
    manquants, differents = [], []
    for chemin, h in attendu.items():
        p = RACINE / chemin
        if not p.is_file():
            manquants.append(chemin)
        elif empreinte(p) != h:
            differents.append(chemin)
    if not manquants and not differents:
        print(f"Les {len(attendu)} fichiers sont à jour.")
        return 0
    for titre, liste in (("Manquants", manquants), ("Différents de la livraison", differents)):
        if liste:
            print(f"{titre} ({len(liste)}) :")
            for c in liste:
                print(f"  - {c}")
    print(f"\n{len(attendu) - len(manquants) - len(differents)} fichier(s) à jour sur {len(attendu)}."
          " Rangez les fichiers livrés (ranger.bat ou python ranger.py) puis relancez.")
    return 1


if __name__ == "__main__":
    sys.exit(generer() if "--generer" in sys.argv[1:] else verifier())
