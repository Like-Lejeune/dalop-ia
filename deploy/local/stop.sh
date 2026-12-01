#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Arrête les services du déploiement local. Équivalent de stop.ps1.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"
[ -f "$LOCAL_DIR/.env" ] && load_env "$LOCAL_DIR/.env"

step "Arrêt des services"
stop_services
if [ "$STOPPED_COUNT" -eq 0 ]; then ok "Aucun service en cours"; else ok "$STOPPED_COUNT service(s) arrêté(s)"; fi
