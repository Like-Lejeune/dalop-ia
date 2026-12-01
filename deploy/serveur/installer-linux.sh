#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Installe DaLoP IA comme services systemd sur un serveur Linux (Debian, Ubuntu, RHEL...).
#   sudo ./deploy/serveur/installer-linux.sh [--sans-demarrage]
# Installe dans /opt/dalop-ia, configuration dans /etc/dalop-ia/dalop.env (secrets générés au
# premier passage, jamais écrasés ensuite), données dans /var/lib/dalop-ia.
# Pour le HTTPS : Caddy (paquet « caddy ») avec deploy/serveur/Caddyfile, voir README.md.
set -euo pipefail

START=1
[ "${1:-}" = "--sans-demarrage" ] && START=0
[ "$(id -u)" -eq 0 ] || { echo "À lancer avec sudo." >&2; exit 1; }
command -v python3 >/dev/null || { echo "Python 3.11 ou plus est requis." >&2; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || { echo "Python 3.11 ou plus est requis." >&2; exit 1; }

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
OPT=/opt/dalop-ia; ETC=/etc/dalop-ia; DATA=/var/lib/dalop-ia

echo "==> Compte de service et dossiers"
id dalop >/dev/null 2>&1 || useradd --system --home-dir "$DATA" --shell /usr/sbin/nologin dalop
install -d -m 755 "$OPT"; install -d -m 750 -o dalop -g dalop "$DATA"
install -d -m 750 -o root -g dalop "$ETC" "$ETC/regles"

echo "==> Installation des composants"
python3 -m venv "$OPT/venv"
"$OPT/venv/bin/pip" install --quiet --upgrade pip
"$OPT/venv/bin/pip" install --quiet "$REPO/engine[api]" "$REPO/gateway" "$REPO/admin"

echo "==> Configuration"
if [ ! -f "$ETC/dalop.env" ]; then
  rand() { python3 -c "import secrets; print(secrets.token_hex($1))"; }
  ADMIN_PASSWORD="$(rand 12)"
  cat > "$ETC/dalop.env" <<CONF
# DaLoP IA — configuration du serveur ($(date +%F))
DLP_EVENTS_FILE=$DATA/events.jsonl
DLP_RULES_DIR=$ETC/regles
DLP_MODE=enforce
DLP_BLOCK_TYPES=SECRET,CARD_NUMBER
DLP_FAIL_MODE=closed
DLP_OPENAI_UPSTREAM=https://api.openai.com
DLP_ANTHROPIC_UPSTREAM=https://api.anthropic.com
DLP_EXTENSION_TOKEN=$(rand 16)
DLP_BROWSER_MODE=mask
DLP_BROWSER_FAIL_MODE=closed
DLP_USER_HASH_KEY=$(rand 32)
DLP_ORG_NAME=
DLP_PRIVACY_CONTACT=
DLP_ADMIN_USER=admin
DLP_ADMIN_PASSWORD=$ADMIN_PASSWORD
CONF
  chown root:dalop "$ETC/dalop.env"; chmod 640 "$ETC/dalop.env"
  echo "    $ETC/dalop.env créé (jeton, clé et mot de passe générés)."
  echo "    Mot de passe de la console : $ADMIN_PASSWORD  (à noter, il ne sera plus affiché)"
else
  echo "    $ETC/dalop.env existe : conservé."
fi

echo "==> Vérification des packs de règles"
set -a; . "$ETC/dalop.env"; set +a
"$OPT/venv/bin/python" -m dlp_engine.layers.rules

echo "==> Services systemd"
install -m 644 "$HERE"/systemd/dalop-*.service /etc/systemd/system/
if [ "$START" -eq 1 ]; then
  systemctl daemon-reload
  systemctl enable --now dalop-moteur dalop-passerelle dalop-console
  systemctl --no-pager --lines=0 status dalop-moteur dalop-passerelle dalop-console || true
else
  echo "    Services copiés, non démarrés (--sans-demarrage)."
fi
echo
echo "Écoute locale : moteur 127.0.0.1:8080, passerelle 127.0.0.1:8090, console 127.0.0.1:8070."
echo "Exposez-les en HTTPS avec Caddy : voir deploy/serveur/README.md."
