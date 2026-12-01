# SPDX-License-Identifier: AGPL-3.0-or-later
# Image unique de DaLoP IA : moteur, passerelle et console. Le service lancé dépend de la
# commande donnée par docker-compose.yml. À construire depuis la racine du dépôt :
#   docker build -f deploy/serveur/Dockerfile -t dalop-ia .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY engine ./engine
COPY gateway ./gateway
COPY admin ./admin
RUN pip install ./engine[api] ./gateway ./admin \
 && useradd --system --uid 10001 --home /nonexistent dalop \
 && mkdir -p /data /regles && chown dalop /data
USER dalop
ENV DLP_EVENTS_FILE=/data/events.jsonl DLP_RULES_DIR=/regles
EXPOSE 8080 8090 8070
CMD ["uvicorn", "dlp_gateway.app:app", "--host", "0.0.0.0", "--port", "8090"]
