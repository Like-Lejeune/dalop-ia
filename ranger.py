#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Range les fichiers livrés : déposez-les dans le dossier a_ranger/, puis lancez ce script
(ou double-cliquez sur ranger.bat sous Windows).

Chaque fichier est reconnu par son contenu (empreinte du MANIFESTE.sha256 livré avec lui) :
deux fichiers de même nom (README.md, app.py...) vont donc chacun au bon endroit. Un fichier
inconnu du manifeste reste dans a_ranger et est signalé. Placez MANIFESTE.sha256 lui-même dans
a_ranger avec les autres : il est rangé en premier.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from verifier_fichiers import MANIFESTE, RACINE, empreinte, lire_manifeste, verifier

A_RANGER = RACINE / "a_ranger"


def main() -> int:
    if not A_RANGER.is_dir():
        A_RANGER.mkdir()
        print("Dossier a_ranger créé : déposez-y les fichiers livrés, puis relancez.")
        return 0
    nouveau = A_RANGER / "MANIFESTE.sha256"
    if nouveau.exists():
        shutil.move(str(nouveau), MANIFESTE)
        print("MANIFESTE.sha256 mis à jour.")
    if not MANIFESTE.exists():
        print("MANIFESTE.sha256 introuvable : il doit accompagner les fichiers livrés.")
        return 1
    par_empreinte: dict[str, list[str]] = {}
    for chemin, h in lire_manifeste().items():
        par_empreinte.setdefault(h, []).append(chemin)
    ranges, inconnus = 0, []
    for f in sorted(p for p in A_RANGER.rglob("*") if p.is_file()):
        # Un même nom reçu deux fois devient « nom (1).ext » au téléchargement : le contenu suffit.
        destinations = par_empreinte.get(empreinte(f), [])
        if not destinations:
            inconnus.append(f.name)
            continue
        for chemin in destinations:
            cible = RACINE / chemin
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, cible)
            print(f"  {f.name:<32} → {chemin}")
        f.unlink()
        ranges += 1
    print(f"\n{ranges} fichier(s) rangé(s).")
    if inconnus:
        print("Restés dans a_ranger (absents du manifeste, ou ancienne version) : " + ", ".join(inconnus))
    print()
    return verifier()


if __name__ == "__main__":
    sys.exit(main())
