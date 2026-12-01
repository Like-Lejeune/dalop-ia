#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Installe un paquet de règles / modèle signé par PsikaLab sur l'instance du VPS, puis redémarre.
#   bash vps/installer-paquet.sh banque-cemac-2026.12.0.dalop
#   bash vps/installer-paquet.sh --retour      revient à la version précédente
#   bash vps/installer-paquet.sh --etat
# La clé publique de l'éditeur doit être dans vps/cles/ (ex. vps/cles/psikalab.pub).
set -euo pipefail
cd "$(dirname "$0")/.."
COMPOSE=(docker compose -f vps/compose.yml --env-file .env.production)
ls vps/cles/*.pub >/dev/null 2>&1 || { echo "ARRÊT : aucune clé publique dans vps/cles/ (ex. psikalab.pub)." >&2; exit 1; }
case "${1:-}" in
  --etat)   exec "${COMPOSE[@]}" run --rm --no-deps -T passerelle python -m dlp_engine.paquets etat ;;
  --retour) "${COMPOSE[@]}" run --rm --no-deps -T passerelle python -m dlp_engine.paquets retour ;;
  ""|-*)    echo "Usage : bash vps/installer-paquet.sh FICHIER.dalop | --retour | --etat" >&2; exit 1 ;;
  *)        f="$(realpath "$1")"; [[ -f "$f" ]] || { echo "ARRÊT : $1 introuvable." >&2; exit 1; }
            "${COMPOSE[@]}" run --rm --no-deps -T -v "$f:/in/paquet.dalop:ro" passerelle \
              python -m dlp_engine.paquets installer /in/paquet.dalop ;;
esac
"${COMPOSE[@]}" restart passerelle >/dev/null
echo "Passerelle redémarrée avec le paquet actif. Vérifiez : https://$(grep -E '^DALOP_DOMAIN=' .env.production | cut -d= -f2)/transparence"
