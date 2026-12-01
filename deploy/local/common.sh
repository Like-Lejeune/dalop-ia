#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Fonctions partagées par deploy.sh, stop.sh et status.sh (Linux, macOS, VPS de recette).

set -euo pipefail

LOCAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$LOCAL_DIR/../.." && pwd)"
RUN_DIR="$LOCAL_DIR/.run"
PID_DIR="$RUN_DIR/pids"
LOG_DIR="$RUN_DIR/logs"
VENV_DIR="$REPO_ROOT/.venv"
VENV_PY="$VENV_DIR/bin/python"
export PYTHONIOENCODING=utf-8 PYTHONUTF8=1

if [ -t 1 ]; then C_STEP=$'\e[36m'; C_OK=$'\e[32m'; C_WARN=$'\e[33m'; C_FAIL=$'\e[31m'; C_END=$'\e[0m'
else C_STEP=""; C_OK=""; C_WARN=""; C_FAIL=""; C_END=""; fi
step() { printf '\n%s==> %s%s\n' "$C_STEP" "$1" "$C_END"; }
ok()   { printf '    %s%s%s\n' "$C_OK" "$1" "$C_END"; }
warn() { printf '    %s%s%s\n' "$C_WARN" "$1" "$C_END"; }
fail() { printf '    %s%s%s\n' "$C_FAIL" "$1" "$C_END"; }

# Charge deploy/local/.env (CLE=valeur) : les services lancés ensuite en héritent.
load_env() {
  local file="$1" line key value
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line#"${line%%[![:space:]]*}"}"
    [[ -z "$line" || "$line" == \#* || "$line" != *=* ]] && continue
    key="${line%%=*}"; value="${line#*=}"
    key="${key%"${key##*[![:space:]]}"}"
    value="${value#"${value%%[![:space:]]*}"}"; value="${value%"${value##*[![:space:]]}"}"
    value="${value%\"}"; value="${value#\"}"; value="${value%\'}"; value="${value#\'}"
    export "$key=$value"
  done < "$file"
}

find_python() {
  local candidate version
  for candidate in python3.13 python3.12 python3.11 python3 python; do
    command -v "$candidate" >/dev/null 2>&1 || continue
    version="$("$candidate" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null)" || continue
    if [ "${version%%.*}" -eq 3 ] && [ "${version#*.}" -ge 11 ]; then
      PYTHON_BIN="$candidate"; PYTHON_VERSION="$version"; return 0
    fi
  done
  return 1
}

port_in_use() {  # port_in_use HOTE PORT
  (exec 3<>"/dev/tcp/$1/$2") >/dev/null 2>&1
}

stop_tree() {
  local pid="$1" child
  for child in $(pgrep -P "$pid" 2>/dev/null || true); do stop_tree "$child"; done
  kill "$pid" 2>/dev/null || true
  for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$pid" 2>/dev/null || return 0; sleep 0.2; done
  kill -9 "$pid" 2>/dev/null || true
}

service_ports() {
  echo "fake-provider ${DLP_FAKE_PROVIDER_PORT:-9000}"
  echo "engine ${DLP_ENGINE_PORT:-8080}"
  echo "gateway ${DLP_GATEWAY_PORT:-8090}"
  echo "admin ${DLP_ADMIN_PORT:-8070}"
}

stop_services() {  # affiche les services arrêtés ; STOPPED_COUNT = nombre
  STOPPED_COUNT=0
  local file pid name port owner
  if [ -d "$PID_DIR" ]; then
    for file in "$PID_DIR"/*.pid; do
      [ -e "$file" ] || continue
      pid="$(tr -d '[:space:]' < "$file")"; name="$(basename "$file" .pid)"
      if kill -0 "$pid" 2>/dev/null; then
        stop_tree "$pid"; ok "$name arrêté (PID $pid)"; STOPPED_COUNT=$((STOPPED_COUNT + 1))
      fi
      rm -f "$file"
    done
  fi
  # Filet de sécurité : un de NOS services resté attaché à un port (PID perdu).
  # On ne touche jamais à un programme étranger : seulement uvicorn lancé avec nos modules.
  while read -r name port; do
    if port_in_use "${DLP_HOST:-127.0.0.1}" "$port" && command -v lsof >/dev/null 2>&1; then
      for owner in $(lsof -t -iTCP:"$port" -sTCP:LISTEN 2>/dev/null || true); do
        if is_our_service "$owner"; then stop_tree "$owner"; ok "$name orphelin arrêté (PID $owner)"; fi
      done
    fi
  done < <(service_ports)
}

is_our_service() {
  local args
  args="$(ps -o args= -p "$1" 2>/dev/null || true)"
  [[ "$args" == *uvicorn* ]] && [[ "$args" =~ (fake_provider:app|dlp_engine\.api\.main:app|dlp_gateway\.app:app|dlp_admin\.app:create_app) ]]
}

start_service() {  # start_service NOM DOSSIER arguments...
  local name="$1" dir="$2"; shift 2
  # Le « & » ne doit porter que sur nohup : sinon un sous-shell garde la sortie ouverte et bloque l'appelant.
  ( cd "$dir" || exit 1
    nohup "$VENV_PY" "$@" </dev/null >"$LOG_DIR/$name.out.log" 2>"$LOG_DIR/$name.err.log" &
    echo $! >"$PID_DIR/$name.pid" )
  tr -d '[:space:]' < "$PID_DIR/$name.pid"
}

wait_healthy() {  # wait_healthy NOM URL PID DELAI
  local name="$1" url="$2" pid="$3" timeout="$4" deadline=$((SECONDS + $4))
  while [ $SECONDS -lt $deadline ]; do
    if ! kill -0 "$pid" 2>/dev/null; then
      fail "$name s'est arrêté au démarrage. Fin du journal :"
      tail -n 20 "$LOG_DIR/$name.err.log" 2>/dev/null | sed 's/^/      /'
      return 1
    fi
    if "$VENV_PY" - "$url" <<'EOF' 2>/dev/null; then return 0; fi
import json, sys, urllib.request
with urllib.request.urlopen(sys.argv[1], timeout=2) as r:
    sys.exit(0 if json.load(r).get("status") == "ok" else 1)
EOF
    sleep 0.5
  done
  fail "$name ne répond pas après ${timeout} s ($url). Voir $LOG_DIR"
  return 1
}
