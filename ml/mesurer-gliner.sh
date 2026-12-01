#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Mesure GLiNER sur ce poste : ./ml/mesurer-gliner.sh [--rapide] [--model DOSSIER]
set -euo pipefail
cd "$(dirname "$0")/.."
[ -x .venv-ml/bin/python ] || python3 -m venv .venv-ml
.venv-ml/bin/pip install --quiet --upgrade pip
.venv-ml/bin/pip install --quiet -e "engine[ner]" psutil
.venv-ml/bin/python -m ml.mesurer_gliner "$@"
