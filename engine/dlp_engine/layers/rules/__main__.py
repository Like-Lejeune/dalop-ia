# SPDX-License-Identifier: AGPL-3.0-or-later
"""Vérifie les packs de règles : python -m dlp_engine.layers.rules [dossier]

Charge les packs intégrés et ceux du dossier indiqué (ou de DLP_RULES_DIR), exécute les exemples
des packs de l'organisation et affiche un résumé. Code de sortie 1 si un pack est invalide.
Utilisé par le déploiement avant de démarrer le moteur, pour un message d'erreur lisible.
"""

import sys

from .detector import RulesDetector
from .packs import BUILTIN_DIR, PackError, env_rules_dir


def main(argv: list[str]) -> int:
    rules_dir = argv[0] if argv else env_rules_dir()
    try:
        detector = RulesDetector(rules_dir=rules_dir)
    except PackError as exc:
        print(f"Pack de règles invalide : {exc}", file=sys.stderr)
        return 1
    for pack in detector.packs:
        origin = "intégré" if pack.source.resolve().parent == BUILTIN_DIR else "organisation"
        print(f"{pack.id} {pack.version} ({origin}) : {len(pack.recognizers)} règle(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
