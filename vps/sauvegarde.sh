#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# DaLoP IA — sauvegarde de l'instance du VPS (programmée chaque nuit par deployer.sh).
#   bash vps/sauvegarde.sh                       crée une sauvegarde (14 gardées)
#   bash vps/sauvegarde.sh --tester              restaure la dernière dans un dossier temporaire et
#                                                vérifie que la console sait la relire
#   bash vps/sauvegarde.sh --restaurer FICHIER   remet une sauvegarde en service (arrêt de quelques secondes)
#
# Contenu : journal d'événements et repérage des outils d'IA (métadonnées seulement, jamais de
# texte), .env.production (secrets : archive lisible par vous seul) et packs de règles vps/regles.
set -euo pipefail

cd "$(dirname "$0")/.."
RACINE="$(pwd)"
ENV_FILE="$RACINE/.env.production"
COMPOSE=(docker compose -f "$RACINE/vps/compose.yml" --env-file "$ENV_FILE")
DOSSIER="${DALOP_SAUVEGARDES:-$HOME/sauvegardes/dalop-ia}"
GARDER=14
UID_APP=10001   # utilisateur des conteneurs (deploy/serveur/Dockerfile)

stop() { printf 'ARRÊT : %s\n' "$1" >&2; exit 1; }
[[ -f "$ENV_FILE" ]] || stop ".env.production absent : lancez d'abord vps/deployer.sh."
umask 077
mkdir -p "$DOSSIER"
TMPS=()
trap 'rm -rf "${TMPS[@]}"' EXIT
tmp() { local d; d=$(mktemp -d); TMPS+=("$d"); printf '%s' "$d"; }

derniere() { ls -1t "$DOSSIER"/dalop-ia-*.tar.gz 2>/dev/null | head -1; }

sauvegarder() {
  local t; t=$(tmp)
  chmod 777 "$t"   # le conteneur (utilisateur $UID_APP) y écrit l'archive des données
  "${COMPOSE[@]}" run --rm --no-deps -T --user "$UID_APP:$UID_APP" -v "$t:/out" passerelle \
    tar czf /out/donnees.tgz -C /data .
  cp "$ENV_FILE" "$t/env.production"
  tar czf "$t/regles.tgz" -C "$RACINE/vps" regles
  local nom; nom="$DOSSIER/dalop-ia-$(date +%Y%m%d-%H%M%S).tar.gz"
  tar czf "$nom" -C "$t" donnees.tgz env.production regles.tgz
  chmod 600 "$nom"
  ls -1t "$DOSSIER"/dalop-ia-*.tar.gz | tail -n +$((GARDER + 1)) | xargs -r rm -f
  printf 'Sauvegarde : %s (%s)\n' "$nom" "$(du -h "$nom" | cut -f1)"
}

tester() {
  local a; a="${1:-$(derniere)}"; [[ -n "$a" ]] || stop "aucune sauvegarde dans $DOSSIER"
  local t; t=$(tmp)
  tar xzf "$a" -C "$t"
  for f in donnees.tgz env.production regles.tgz; do [[ -s "$t/$f" ]] || stop "$f manquant dans $a"; done
  grep -q '^DLP_EXTENSION_TOKEN=.\{32,\}' "$t/env.production" || stop "secrets absents de la sauvegarde"
  mkdir -p "$t/data" && tar xzf "$t/donnees.tgz" -C "$t/data" && chmod -R a+rX "$t" && chmod 755 "$t"
  # Ce que contient l'archive, compté ici ; puis relecture par le vrai code de la console, dans un
  # conteneur, sur les données restaurées : les deux comptes doivent être identiques.
  local attendus=0
  [[ -f "$t/data/events.jsonl" ]] && attendus=$(grep -v '"event_type": *"heartbeat"' "$t/data/events.jsonl" | grep -c . || true)
  local lu lus postes
  lu=$("${COMPOSE[@]}" run --rm --no-deps -T -v "$t/data:/restaure:ro" console python -c '
from dlp_admin.store import EventStore
s = EventStore("/restaure/events.jsonl")
print(len(s.events()), len(s.devices()))
')
  read -r lus postes <<<"$lu"
  [[ "$lus" == "$attendus" ]] || stop "la console relit $lus événements sur $attendus présents dans l'archive"
  printf 'Restauration testée : %s — %s événements et %s poste(s) relus par la console.\n' "$(basename "$a")" "$lus" "$postes"
}

restaurer() {
  local a="$1"; [[ -f "$a" ]] || stop "fichier introuvable : $a"
  tester "$a" >/dev/null
  local t; t=$(tmp)
  tar xzf "$a" -C "$t"; chmod 755 "$t"; chmod 644 "$t/donnees.tgz"
  sauvegarder >/dev/null   # filet de sécurité : l'état actuel est gardé avant d'être remplacé
  "${COMPOSE[@]}" stop passerelle console >/dev/null
  "${COMPOSE[@]}" run --rm --no-deps -T --user "$UID_APP:$UID_APP" -v "$t:/in:ro" passerelle \
    sh -c 'find /data -mindepth 1 -delete && tar xzf /in/donnees.tgz -C /data'
  "${COMPOSE[@]}" start passerelle console >/dev/null
  printf 'Données restaurées depuis %s. Les secrets sont dans l'"'"'archive (env.production) si besoin.\n' "$(basename "$a")"
}

case "${1:-}" in
  "")           sauvegarder ;;
  --tester)     tester "${2:-}" ;;
  --restaurer)  [[ -n "${2:-}" ]] || stop "indiquez l'archive à restaurer"; restaurer "$2" ;;
  *)            stop "option inconnue : $1 (--tester, --restaurer FICHIER)" ;;
esac
