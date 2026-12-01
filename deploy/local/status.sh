#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Affiche l'état des services du déploiement local. Équivalent de status.ps1.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"
[ -f "$LOCAL_DIR/.env" ] && load_env "$LOCAL_DIR/.env"
HOST="${DLP_HOST:-127.0.0.1}"

healthy() {
  local py="$VENV_PY"; [ -x "$py" ] || py=python3
  "$py" - "$1" <<'EOF' 2>/dev/null
import json, sys, urllib.request
with urllib.request.urlopen(sys.argv[1], timeout=2) as r:
    sys.exit(0 if json.load(r).get("status") == "ok" else 1)
EOF
}

step "État des services"
ALL_UP=1
while read -r name port; do
  pid=""; [ -f "$PID_DIR/$name.pid" ] && pid="$(tr -d '[:space:]' < "$PID_DIR/$name.pid")"
  url="http://$HOST:$port/health"
  label="$(printf '%-14s' "$name")"
  if healthy "$url"; then
    ok "$label en marche   $url (PID ${pid:-?})"
  elif [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    warn "$label démarré mais ne répond pas   $url (PID $pid)"; ALL_UP=0
  elif [ "$name" = "fake-provider" ]; then
    echo "    $label arrêté (utilisé seulement sans fournisseur réel)"
  elif [ "$name" = "admin" ]; then
    echo "    $label désactivée (option --with-admin)"
  else
    fail "$label arrêté"; ALL_UP=0
  fi
done < <(service_ports)

EVENTS="${DLP_EVENTS_FILE:-$LOG_DIR/events.jsonl}"
if [ -s "$EVENTS" ]; then
  echo
  echo "    $(grep -c . "$EVENTS") événement(s) de sécurité dans $EVENTS"
  tail -n 5 "$EVENTS" | python3 -c '
import json, sys
for line in sys.stdin:
    e = json.loads(line)
    print("      {}  {:<9} {:<10} {}".format(e["timestamp"], e["provider"], e["action"], ", ".join(e["finding_types"])))
'
fi
[ "$ALL_UP" -eq 1 ]
