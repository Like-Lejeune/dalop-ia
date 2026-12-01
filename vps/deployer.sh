#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# DaLoP IA — installe et met à jour l'instance du VPS. À relancer après chaque « git pull » :
#   cd /var/www/psikalab/dalop-ia && git pull && bash vps/deployer.sh
#
# 1er passage : crée .env.production avec les secrets générés, puis s'arrête pour relecture.
# Passages suivants : vérifie la configuration, le DNS et les ports, construit et démarre les
# conteneurs, configure le HTTPS (nginx + certbot si nginx tient déjà les ports 80/443, sinon
# Caddy), fait un contrôle de sécurité et programme la sauvegarde de 3 h 15.
set -euo pipefail

cd "$(dirname "$0")/.."
RACINE="$(pwd)"
ENV_FILE="$RACINE/.env.production"
COMPOSE=(docker compose -f "$RACINE/vps/compose.yml" --env-file "$ENV_FILE")
CERT_NAME=dalop-ia
WEBROOT=/var/www/letsencrypt
NGINX_SITE=/etc/nginx/sites-available/dalop-ia.conf

if [[ -t 1 ]]; then B=$'\e[1m'; V=$'\e[32m'; J=$'\e[33m'; R=$'\e[31m'; N=$'\e[0m'; else B=; V=; J=; R=; N=; fi
info() { printf '\n%s==> %s%s\n' "$B" "$1" "$N"; }
ok()   { printf '  %sok%s     %s\n' "$V" "$N" "$1"; }
warn() { printf '  %s!%s      %s\n' "$J" "$N" "$1"; }
stop() { printf '\n  %sARRÊT%s  %s\n\n' "$R" "$N" "$1" >&2; exit 1; }
val()  { [[ -f "$ENV_FILE" ]] && grep -E "^$1=" "$ENV_FILE" | tail -1 | cut -d= -f2- || true; }
regler() {
  if grep -qE "^$1=" "$ENV_FILE"; then sed -i "s|^$1=.*|$1=$2|" "$ENV_FILE"; else printf '%s=%s\n' "$1" "$2" >> "$ENV_FILE"; fi
}
secret() { python3 -c "import secrets; print(secrets.token_hex($1))"; }
pris()   { ss -ltnH 2>/dev/null | awk '{print $4}' | grep -qE "[:.]$1\$"; }
SUDO=""; [[ $(id -u) -ne 0 ]] && SUDO="sudo"

printf '%sDaLoP IA — déploiement sur le VPS%s (%s)\n' "$B" "$N" "$RACINE"

# ------------------------------------------------------------------ 1. Prérequis
info "1. Prérequis"
for cmd in docker curl python3 ss git; do
  command -v "$cmd" >/dev/null || stop "Commande « $cmd » introuvable sur le VPS."
done
docker compose version >/dev/null 2>&1 || stop "Docker Compose (docker compose) est requis."
docker info >/dev/null 2>&1 || stop "Docker ne répond pas (le compte est-il dans le groupe docker ?)."
ok "docker, docker compose, curl, python3"

# ------------------------------------------------------------------ 2. Configuration
info "2. Configuration (.env.production)"
if [[ ! -f "$ENV_FILE" ]]; then
  umask 077
  sed -e "s|^DLP_EXTENSION_TOKEN=__GENERE__|DLP_EXTENSION_TOKEN=$(secret 24)|" \
      -e "s|^DLP_USER_HASH_KEY=__GENERE__|DLP_USER_HASH_KEY=$(secret 32)|" \
      -e "s|^DLP_ADMIN_PASSWORD=__GENERE__|DLP_ADMIN_PASSWORD=$(secret 12)|" \
      "$RACINE/vps/.env.production.exemple" > "$ENV_FILE"
  chmod 600 "$ENV_FILE"
  ok ".env.production créé : jeton de l'extension, clé de pseudonymisation et mot de passe générés"
  printf '\n  Ouvrez-le (nano .env.production) et vérifiez :\n'
  printf '    - DALOP_DOMAIN et CONSOLE_DOMAIN (sous-domaines pointant vers ce VPS)\n'
  printf '    - CERTBOT_EMAIL (obligatoire si nginx fait le HTTPS)\n'
  printf '    - CONSOLE_ALLOW_IPS (votre adresse IP, conseillé)\n'
  printf '  Puis relancez : bash vps/deployer.sh\n\n'
  exit 0
fi
chmod 600 "$ENV_FILE"
DALOP_DOMAIN=$(val DALOP_DOMAIN); CONSOLE_DOMAIN=$(val CONSOLE_DOMAIN)
[[ -n "$DALOP_DOMAIN" && -n "$CONSOLE_DOMAIN" ]] || stop "DALOP_DOMAIN et CONSOLE_DOMAIN doivent être renseignés."
[[ "$DALOP_DOMAIN" != "$CONSOLE_DOMAIN" ]] || stop "DALOP_DOMAIN et CONSOLE_DOMAIN doivent être différents."
for k in DLP_EXTENSION_TOKEN DLP_USER_HASH_KEY; do
  v=$(val "$k"); [[ ${#v} -ge 32 && "$v" != *__GENERE__* ]] || stop "$k trop court ou non généré (32 caractères minimum)."
done
pw=$(val DLP_ADMIN_PASSWORD); [[ ${#pw} -ge 12 && "$pw" != *change* ]] || stop "DLP_ADMIN_PASSWORD trop faible (12 caractères minimum)."
if git -C "$RACINE" ls-files --error-unmatch .env.production >/dev/null 2>&1; then
  stop ".env.production est suivi par git : retirez-le (git rm --cached .env.production) et changez les secrets."
fi
ok "domaines $DALOP_DOMAIN et $CONSOLE_DOMAIN ; secrets présents ; fichier lisible par vous seul"

# ------------------------------------------------------------------ 3. DNS
info "3. DNS"
IP_VPS="${VPS_IP:-$(curl -4 -s --max-time 6 https://api.ipify.org || true)}"
[[ -n "$IP_VPS" ]] || IP_VPS=$(hostname -I | awk '{print $1}')
for d in "$DALOP_DOMAIN" "$CONSOLE_DOMAIN"; do
  ip=$(getent ahostsv4 "$d" | awk 'NR==1{print $1}')
  [[ -n "$ip" ]] || stop "$d ne résout pas : créez l'enregistrement A vers $IP_VPS (propagation : quelques minutes à 1 h)."
  [[ "$ip" == "$IP_VPS" ]] || stop "$d pointe vers $ip, pas vers ce VPS ($IP_VPS)."
  ok "$d → $ip"
done

# ------------------------------------------------------------------ 4. Ports et mode HTTPS
info "4. Ports et HTTPS"
caddy_actif=false
"${COMPOSE[@]}" --profile caddy ps caddy 2>/dev/null | grep -qE "Up|running" && caddy_actif=true
if (pris 443 || pris 80) && ! $caddy_actif; then
  command -v nginx >/dev/null || stop "Les ports 80/443 sont tenus par un serveur web autre que nginx : configuration à faire à la main."
  MODE=nginx
  [[ -n "$(val CERTBOT_EMAIL)" ]] || stop "CERTBOT_EMAIL est requis (certificats Let's Encrypt via nginx)."
  command -v certbot >/dev/null || stop "certbot est requis : sudo apt install certbot"
  ok "ports 80/443 tenus par nginx : il relaiera les deux sous-domaines (HTTPS par certbot)"
else
  MODE=caddy
  ok "ports 80/443 libres : Caddy fera le HTTPS"
fi
for spec in "PORT_PASSERELLE 8190" "PORT_CONSOLE 8170"; do
  set -- $spec
  if [[ -z "$(val "$1")" ]]; then
    for p in $(seq "$2" $(( $2 + 9 ))); do pris "$p" || { regler "$1" "$p"; break; }; done
    [[ -n "$(val "$1")" ]] || stop "Aucun port libre entre $2 et $(( $2 + 9 )) pour $1."
  fi
done
PORT_PASSERELLE=$(val PORT_PASSERELLE); PORT_CONSOLE=$(val PORT_CONSOLE)
ok "passerelle sur 127.0.0.1:$PORT_PASSERELLE, console sur 127.0.0.1:$PORT_CONSOLE (local seulement)"
PROFIL=(); [[ $MODE == caddy ]] && PROFIL=(--profile caddy)

# ------------------------------------------------------------------ 5. Construction
info "5. Construction et packs de règles"
"${COMPOSE[@]}" build --quiet passerelle >/dev/null || stop "Échec de la construction de l'image."
ok "image construite"
"${COMPOSE[@]}" run --rm --no-deps passerelle python -m dlp_engine.layers.rules \
  | sed 's/^/         /' || stop "Pack de règles invalide dans vps/regles : corrigez-le puis relancez."

# ------------------------------------------------------------------ 6. Démarrage
info "6. Démarrage"
"${COMPOSE[@]}" "${PROFIL[@]}" up -d --remove-orphans >/dev/null
for svc in "passerelle $PORT_PASSERELLE" "console $PORT_CONSOLE"; do
  set -- $svc
  for _ in $(seq 1 30); do curl -s -o /dev/null "http://127.0.0.1:$2/health" && break; sleep 2; done
  curl -s -o /dev/null "http://127.0.0.1:$2/health" || stop "$1 ne répond pas : ${COMPOSE[*]} logs $1"
  ok "$1 répond"
done

# ------------------------------------------------------------------ 7. nginx + certbot
if [[ $MODE == nginx ]]; then
  info "7. nginx et certificats"
  $SUDO mkdir -p "$WEBROOT"
  $SUDO tee /etc/nginx/dalop-proxy-headers.conf >/dev/null <<'CONF'
# DaLoP IA — en-têtes transmis aux conteneurs (écrit par vps/deployer.sh)
proxy_http_version 1.1;
proxy_set_header Host $host;
# Remplace (et n'ajoute pas) : un visiteur ne peut pas se faire passer pour une autre adresse.
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_read_timeout 120s;
CONF
  allow=""
  for a in $(val CONSOLE_ALLOW_IPS); do allow+="        allow $a;"$'\n'; done
  [[ -n "$allow" ]] && allow+="        deny all;"$'\n'
  rate=$(val LIMITE_PAR_MINUTE); rate=${rate:-60}
  # IPv6 seulement si le VPS le prend en charge (sinon nginx refuse de démarrer).
  v6() { [[ -f /proc/net/if_inet6 ]] && echo "    listen [::]:$1${2:+ $2};"; return 0; }
  cert_ok=false
  $SUDO test -f "/etc/letsencrypt/live/$CERT_NAME/fullchain.pem" && cert_ok=true

  ecrire_site() {   # $1 = true : avec HTTPS
    {
      echo "# DaLoP IA — écrit par vps/deployer.sh ; relancez le script plutôt que de modifier ce fichier."
      echo "limit_req_zone \$binary_remote_addr zone=dalop_inspect:10m rate=${rate}r/m;"
      echo
      echo "server {"
      echo "    listen 80;"
      v6 80
      echo "    server_name $DALOP_DOMAIN $CONSOLE_DOMAIN;"
      echo "    server_tokens off;"
      echo "    location /.well-known/acme-challenge/ { root $WEBROOT; }"
      if $1; then
        echo "    location / { return 301 https://\$host\$request_uri; }"
      else
        echo "    location / { return 503 'DaLoP IA : certificat en cours de creation'; }"
      fi
      echo "}"
      if $1; then
        local ssl="    ssl_certificate /etc/letsencrypt/live/$CERT_NAME/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$CERT_NAME/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    server_tokens off;
    client_max_body_size 1m;
    add_header Strict-Transport-Security \"max-age=31536000\" always;
    add_header X-Content-Type-Options nosniff always;"
        cat <<SITE

server {
    listen 443 ssl;
$(v6 443 ssl)
    server_name $DALOP_DOMAIN;
$ssl
    location /dlp/v1/browser/ {
        limit_req zone=dalop_inspect burst=20 nodelay;
        limit_req_status 429;
        proxy_pass http://127.0.0.1:$PORT_PASSERELLE;
        include /etc/nginx/dalop-proxy-headers.conf;
    }
    location / {
        proxy_pass http://127.0.0.1:$PORT_PASSERELLE;
        include /etc/nginx/dalop-proxy-headers.conf;
        proxy_buffering off;
    }
}

server {
    listen 443 ssl;
$(v6 443 ssl)
    server_name $CONSOLE_DOMAIN;
$ssl
    location / {
$allow        proxy_pass http://127.0.0.1:$PORT_CONSOLE;
        include /etc/nginx/dalop-proxy-headers.conf;
    }
}
SITE
      fi
    } | $SUDO tee "$NGINX_SITE" >/dev/null
    if [[ -d /etc/nginx/sites-enabled ]]; then
      $SUDO ln -sf "$NGINX_SITE" /etc/nginx/sites-enabled/dalop-ia.conf
    else
      $SUDO ln -sf "$NGINX_SITE" /etc/nginx/conf.d/dalop-ia.conf
    fi
    $SUDO nginx -t >/dev/null 2>&1 || { $SUDO nginx -t; stop "Configuration nginx refusée : rien n'a été rechargé."; }
    $SUDO nginx -s reload 2>/dev/null || $SUDO systemctl reload nginx
  }

  if ! $cert_ok; then
    ecrire_site false
    ok "nginx prêt pour la vérification Let's Encrypt"
    $SUDO certbot certonly --webroot -w "$WEBROOT" --cert-name "$CERT_NAME" \
      -d "$DALOP_DOMAIN" -d "$CONSOLE_DOMAIN" -m "$(val CERTBOT_EMAIL)" --agree-tos -n \
      --deploy-hook "nginx -s reload" >/dev/null \
      || stop "certbot n'a pas obtenu le certificat (DNS, port 80 ouvert ?) : voir /var/log/letsencrypt/"
    ok "certificat Let's Encrypt obtenu (renouvellement automatique par certbot)"
  else
    ok "certificat déjà présent"
  fi
  ecrire_site true
  ok "nginx relaie $DALOP_DOMAIN et $CONSOLE_DOMAIN en HTTPS"
  [[ -n "$allow" ]] && ok "console réservée à : $(val CONSOLE_ALLOW_IPS)" || warn "console ouverte à toutes les adresses (mot de passe exigé) : renseignez CONSOLE_ALLOW_IPS"
fi

# ------------------------------------------------------------------ 8. Contrôle de sécurité
info "8. Contrôle de sécurité"
code() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
G="http://127.0.0.1:$PORT_PASSERELLE"; C="http://127.0.0.1:$PORT_CONSOLE"
for p in "$PORT_PASSERELLE" "$PORT_CONSOLE"; do
  ss -ltnH | awk '{print $4}' | grep -qE "^(0\.0\.0\.0|\*|\[::\]):$p\$" && stop "Le port $p est ouvert à tous : il doit rester local."
done
ok "conteneurs joignables en local seulement"
[[ $(code "$C/") == 401 ]] || stop "La console répond sans mot de passe."
ok "console : mot de passe exigé"
[[ $(code -X POST "$G/dlp/v1/browser/inspect" -H 'Content-Type: application/json' -d '{"content":"test","site":"controle","trigger":"test"}') == 401 ]] \
  || stop "La route de l'extension répond sans jeton."
ok "extension : jeton exigé"
if [[ "$(val DLP_API_PROXY)" == off ]]; then
  [[ $(code -X POST "$G/openai/v1/chat/completions" -H 'Content-Type: application/json' -d '{}') == 403 ]] \
    || stop "Le relais OpenAI devrait être désactivé (DLP_API_PROXY=off)."
  ok "relais OpenAI / Anthropic désactivé"
else
  warn "relais OpenAI / Anthropic actif (DLP_API_PROXY=on)"
fi
curl -s -D - -o /dev/null "$G/transparence" | grep -qi "content-security-policy: default-src 'none'" \
  || stop "Écran de transparence sans politique de sécurité stricte."
ok "écran de transparence : aucune ressource externe ni script"
[[ $(stat -c %a "$ENV_FILE") == 600 ]] && ok ".env.production : droits 600"

# ------------------------------------------------------------------ 9. HTTPS
info "9. HTTPS"
CA=(); [[ -n "${DALOP_CA_FILE:-}" ]] && CA=(--cacert "$DALOP_CA_FILE")
for d in "$DALOP_DOMAIN" "$CONSOLE_DOMAIN"; do
  attendu=200; [[ $d == "$CONSOLE_DOMAIN" ]] && attendu=401
  c=000
  for _ in $(seq 1 45); do
    c=$(code --noproxy '*' "${CA[@]}" --resolve "$d:443:127.0.0.1" "https://$d/health")
    [[ $d == "$CONSOLE_DOMAIN" ]] && c=$(code --noproxy '*' "${CA[@]}" --resolve "$d:443:127.0.0.1" "https://$d/")
    [[ $c == "$attendu" || ($d == "$CONSOLE_DOMAIN" && $c == 403) ]] && break
    sleep 2
  done
  [[ $c == "$attendu" || ($d == "$CONSOLE_DOMAIN" && $c == 403) ]] || stop "https://$d ne répond pas correctement (code $c)."
  ok "https://$d (certificat valide, code $c)"
done

# ------------------------------------------------------------------ 10. Sauvegarde programmée
info "10. Sauvegarde"
ligne="15 3 * * * cd $RACINE && bash vps/sauvegarde.sh >> $RACINE/vps/sauvegarde.log 2>&1"
if command -v crontab >/dev/null; then
  if crontab -l 2>/dev/null | grep -qF "vps/sauvegarde.sh"; then
    ok "sauvegarde déjà programmée (3 h 15 chaque nuit)"
  else
    (crontab -l 2>/dev/null; echo "$ligne") | crontab -
    ok "sauvegarde programmée chaque nuit à 3 h 15"
  fi
else
  warn "crontab absent : programmez vous-même « bash vps/sauvegarde.sh »"
fi

printf '\n%sDaLoP IA est en ligne.%s\n' "$B" "$N"
printf '  Passerelle, transparence : https://%s/transparence\n' "$DALOP_DOMAIN"
printf '  Page d'"'"'essai :            https://%s/dlp-test/\n' "$DALOP_DOMAIN"
printf '  Console :                 https://%s  (utilisateur %s)\n' "$CONSOLE_DOMAIN" "$(val DLP_ADMIN_USER)"
printf '  Jeton de l'"'"'extension :     grep DLP_EXTENSION_TOKEN .env.production\n\n'
