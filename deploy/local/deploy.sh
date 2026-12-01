#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Déploiement local automatisé de DaLoP IA (Linux, macOS, VPS de recette).
# Équivalent de deploy.ps1.
#
#   ./deploy/local/deploy.sh [--skip-tests] [--with-ner] [--fresh] [--no-smoke] [--with-admin] [--demo-data]

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

SKIP_TESTS=0; WITH_NER=0; FRESH=0; NO_SMOKE=0; WITH_ADMIN=0; DEMO_DATA=0
for arg in "$@"; do
  case "$arg" in
    --skip-tests) SKIP_TESTS=1 ;;
    --with-ner) WITH_NER=1 ;;
    --fresh) FRESH=1 ;;
    --no-smoke) NO_SMOKE=1 ;;
    --with-admin) WITH_ADMIN=1 ;;
    --demo-data) DEMO_DATA=1; WITH_ADMIN=1 ;;
    -h|--help) sed -n '3,6p' "$0"; exit 0 ;;
    *) fail "Option inconnue : $arg"; exit 1 ;;
  esac
done
START=$SECONDS

echo "Déploiement local — DaLoP IA"
echo "Dépôt : $REPO_ROOT"

# ------------------------------------------------------------------ 1. Prérequis
step "Vérification des prérequis"
if ! find_python; then
  fail "Python 3.11 ou plus récent est introuvable (paquet python3.11+ et python3-venv)."
  exit 1
fi
ok "Python $PYTHON_VERSION ($PYTHON_BIN)"

ENV_FILE="$LOCAL_DIR/.env"
if [ ! -f "$ENV_FILE" ]; then
  cp "$LOCAL_DIR/.env.example" "$ENV_FILE"
  warn "Fichier de configuration créé : $ENV_FILE (valeurs par défaut, modifiables)"
fi
load_env "$ENV_FILE"
# Jeton de l'extension navigateur : généré une fois, puis conservé dans .env.
if [ -z "${DLP_EXTENSION_TOKEN:-}" ]; then
  DLP_EXTENSION_TOKEN="$("$PYTHON_BIN" -c 'import secrets; print(secrets.token_hex(16))')"
  export DLP_EXTENSION_TOKEN
  if grep -q '^[[:space:]]*DLP_EXTENSION_TOKEN=' "$ENV_FILE"; then
    tmp="$(mktemp)"
    awk -v t="$DLP_EXTENSION_TOKEN" '/^[[:space:]]*DLP_EXTENSION_TOKEN=/{print "DLP_EXTENSION_TOKEN=" t; next} {print}' "$ENV_FILE" > "$tmp"
    cat "$tmp" > "$ENV_FILE"; rm -f "$tmp"
  else
    printf '\n# Jeton partagé avec l'"'"'extension navigateur\nDLP_EXTENSION_TOKEN=%s\n' "$DLP_EXTENSION_TOKEN" >> "$ENV_FILE"
  fi
  ok "Jeton de l'extension navigateur généré et enregistré dans .env"
fi
[ "$WITH_NER" -eq 1 ] && export DLP_ENABLE_NER=1
[ "$WITH_ADMIN" -eq 1 ] && export DLP_ENABLE_ADMIN=1
WITH_CONSOLE=0; [ "${DLP_ENABLE_ADMIN:-0}" = "1" ] && WITH_CONSOLE=1
if [ "$WITH_CONSOLE" -eq 1 ]; then
  if [ -z "${DLP_ADMIN_PASSWORD:-}" ]; then
    fail "DLP_ADMIN_PASSWORD est vide dans $ENV_FILE : la console refuse de démarrer sans mot de passe."; exit 1
  fi
  [ "$DLP_ADMIN_PASSWORD" = "change-moi-admin" ] && warn "Mot de passe de la console par défaut : changez DLP_ADMIN_PASSWORD dans $ENV_FILE"
fi

mkdir -p "$PID_DIR" "$LOG_DIR"
[ -z "${DLP_EVENTS_FILE:-}" ] && export DLP_EVENTS_FILE="$LOG_DIR/events.jsonl"
[ -z "${DLP_RULES_DIR:-}" ] && export DLP_RULES_DIR="$LOCAL_DIR/regles"
mkdir -p "$DLP_RULES_DIR"

HOST="${DLP_HOST:-127.0.0.1}"
ENGINE_PORT="${DLP_ENGINE_PORT:-8080}"
GATEWAY_PORT="${DLP_GATEWAY_PORT:-8090}"
PROVIDER_PORT="${DLP_FAKE_PROVIDER_PORT:-9000}"
ADMIN_PORT="${DLP_ADMIN_PORT:-8070}"
USE_FAKE=0
if [ -z "${DLP_OPENAI_UPSTREAM:-}" ] && [ -z "${DLP_ANTHROPIC_UPSTREAM:-}" ]; then
  USE_FAKE=1
  export DLP_OPENAI_UPSTREAM="http://$HOST:$PROVIDER_PORT" DLP_ANTHROPIC_UPSTREAM="http://$HOST:$PROVIDER_PORT"
  ok "Fournisseurs : simulés en local (aucune clé, aucun coût)"
else
  warn "Fournisseurs réels : OpenAI=${DLP_OPENAI_UPSTREAM:-} Anthropic=${DLP_ANTHROPIC_UPSTREAM:-}"
fi

# --------------------------------------------------------- 2. Arrêt précédent
step "Arrêt du déploiement précédent"
stop_services
[ "$STOPPED_COUNT" -eq 0 ] && ok "Aucun service en cours"
CHECK="moteur:$ENGINE_PORT passerelle:$GATEWAY_PORT"
[ "$USE_FAKE" -eq 1 ] && CHECK="$CHECK fournisseur-simulé:$PROVIDER_PORT"
[ "$WITH_CONSOLE" -eq 1 ] && CHECK="$CHECK console:$ADMIN_PORT"
for item in $CHECK; do
  if port_in_use "$HOST" "${item##*:}"; then
    fail "Le port ${item##*:} (${item%%:*}) est déjà utilisé par un autre programme."
    fail "Libérez-le ou changez le port dans $ENV_FILE"
    exit 1
  fi
done
: > "$DLP_EVENTS_FILE"

# ------------------------------------------------------------ 3. Installation
step "Installation des composants"
if [ "$FRESH" -eq 1 ] && [ -d "$VENV_DIR" ]; then rm -rf "$VENV_DIR"; ok "Ancien environnement virtuel supprimé"; fi
if [ ! -x "$VENV_PY" ]; then
  "$PYTHON_BIN" -m venv "$VENV_DIR" || { fail "Création de .venv impossible (paquet python3-venv ?)"; exit 1; }
  ok "Environnement virtuel créé : $VENV_DIR"
fi
EXTRAS="engine[api,dev]"
[ "${DLP_ENABLE_NER:-0}" = "1" ] && EXTRAS="engine[api,dev,ner]"
cd "$REPO_ROOT"
"$VENV_PY" -m pip install --quiet --upgrade pip
"$VENV_PY" -m pip install --quiet -e "$EXTRAS" -e gateway -e sdks/python -e admin -r deploy/smoke/requirements.txt \
  || { fail "Échec de l'installation (voir les messages ci-dessus)"; exit 1; }
ok "Moteur, passerelle, console et SDK Python installés ($EXTRAS)"

# ------------------------------------------------------------------ 4. Tests
if [ "$SKIP_TESTS" -eq 1 ]; then
  step "Tests automatiques : ignorés (--skip-tests)"
else
  step "Tests automatiques"
  # Les tests ne doivent pas écrire dans le journal d'événements du déploiement.
  env -u DLP_EVENTS_FILE -u DLP_RULES_DIR "$VENV_PY" -m pytest -q || { fail "Des tests échouent : déploiement interrompu."; exit 1; }
  ok "Tous les tests passent"
fi

# ------------------------------------------------------- 5. Packs de règles
step "Packs de règles"
PACKS_OUT=$("$VENV_PY" -m dlp_engine.layers.rules 2>&1) || { fail "$PACKS_OUT"; fail "Corrigez le pack dans $DLP_RULES_DIR puis relancez."; exit 1; }
ok "$(echo "$PACKS_OUT" | wc -l | tr -d ' ') pack(s) chargé(s) : $(echo "$PACKS_OUT" | cut -d' ' -f1 | paste -sd ' ' -)"

# --------------------------------------------------------------- 6. Démarrage
step "Démarrage des services"
TIMEOUT=30
[ "${DLP_ENABLE_NER:-0}" = "1" ] && TIMEOUT=600
SERVICES=()
[ "$USE_FAKE" -eq 1 ] && SERVICES+=("fake-provider|$REPO_ROOT/deploy/smoke|$PROVIDER_PORT|fake_provider:app")
SERVICES+=("engine|$REPO_ROOT|$ENGINE_PORT|dlp_engine.api.main:app")
SERVICES+=("gateway|$REPO_ROOT|$GATEWAY_PORT|dlp_gateway.app:app")
[ "$WITH_CONSOLE" -eq 1 ] && SERVICES+=("admin|$REPO_ROOT|$ADMIN_PORT|dlp_admin.app:create_app --factory")
for spec in "${SERVICES[@]}"; do
  IFS='|' read -r name dir port module <<< "$spec"
  # shellcheck disable=SC2086 # "module" peut contenir --factory
  pid="$(start_service "$name" "$dir" -m uvicorn $module --host "$HOST" --port "$port")"
  if ! wait_healthy "$name" "http://$HOST:$port/health" "$pid" "$TIMEOUT"; then
    stop_services; exit 1
  fi
  ok "$name prêt sur http://$HOST:$port (PID $pid)"
done

# ------------------------------------------------------- 7. Tests de fumée
SMOKE_OK=1
if [ "$NO_SMOKE" -eq 1 ]; then
  step "Tests de fumée : ignorés (--no-smoke)"
else
  step "Tests de fumée de bout en bout"
  ARGS=(--engine "http://$HOST:$ENGINE_PORT" --gateway "http://$HOST:$GATEWAY_PORT" --events-file "$DLP_EVENTS_FILE")
  [ "$USE_FAKE" -eq 1 ] && ARGS+=(--provider "http://$HOST:$PROVIDER_PORT")
  [ "$WITH_CONSOLE" -eq 1 ] && ARGS+=(--admin "http://$HOST:$ADMIN_PORT")
  "$VENV_PY" deploy/smoke/smoke_test.py "${ARGS[@]}" || SMOKE_OK=0
  if command -v php >/dev/null 2>&1; then
    step "SDK PHP contre le moteur déployé"
    DLP_URL="http://$HOST:$ENGINE_PORT" php sdks/php/tests/run.php || SMOKE_OK=0
  else
    warn "PHP introuvable : tests du SDK PHP ignorés"
  fi
fi

# ------------------------------------------------- Données de démonstration
if [ "$DEMO_DATA" -eq 1 ]; then
  step "Données de démonstration pour la console"
  "$VENV_PY" -m dlp_admin.demo --out "$DLP_EVENTS_FILE" --days 14 --append
  warn 'Événements fictifs ajoutés au journal (marqués "demo") : un nouveau déploiement les efface.'
fi

# ------------------------------------------------------------------ Résumé
echo
if [ "$SMOKE_OK" -eq 1 ]; then
  printf '%sDéploiement local réussi en %s s.%s\n' "$C_OK" "$((SECONDS - START))" "$C_END"
else
  printf '%sServices démarrés, mais des tests de fumée échouent (voir ci-dessus). Journaux : %s%s\n' "$C_FAIL" "$LOG_DIR" "$C_END"
fi
echo
echo "  Moteur       http://$HOST:$ENGINE_PORT/docs"
echo "  Passerelle   http://$HOST:$GATEWAY_PORT  (OpenAI : /openai/v1, Anthropic : /anthropic)"
[ "$USE_FAKE" -eq 1 ] && echo "  Fournisseur  http://$HOST:$PROVIDER_PORT  (simulé)"
[ "$WITH_CONSOLE" -eq 1 ] && echo "  Console      http://$HOST:$ADMIN_PORT  (utilisateur : ${DLP_ADMIN_USER:-admin})"
echo "  Page d'essai http://$HOST:$GATEWAY_PORT/dlp-test/"
echo "  Extension    dossier $REPO_ROOT/extension  (jeton : $DLP_EXTENSION_TOKEN)"
echo "  Événements   $DLP_EVENTS_FILE"
echo "  Règles       $DLP_RULES_DIR (packs propres à l'organisation)"
echo "  Journaux     $LOG_DIR"
echo
echo "  État     : ./deploy/local/status.sh"
echo "  Arrêt    : ./deploy/local/stop.sh"
[ "$SMOKE_OK" -eq 1 ] || exit 1
