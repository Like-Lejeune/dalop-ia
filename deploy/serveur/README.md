# DaLoP IA — installation sur un serveur

Le déploiement local (`deploy/local/`) sert aux essais sur un poste. Pour protéger toute une
organisation, DaLoP IA tourne sur **un serveur du réseau interne**, en services qui démarrent
seuls, derrière **HTTPS**. Trois façons de l'installer, au choix :

| Serveur | Commande | Ce qui est installé |
| --- | --- | --- |
| Linux (systemd) | `sudo ./deploy/serveur/installer-linux.sh` | `/opt/dalop-ia`, services `dalop-moteur`, `dalop-passerelle`, `dalop-console` |
| Windows Server | `powershell -ExecutionPolicy Bypass -File .\deploy\serveur\windows\installer-windows.ps1 -AvecHttps -NomServeur dalop.intranet.example` | `C:\DaLoP-IA`, services `DaLoP-Moteur`, `DaLoP-Passerelle`, `DaLoP-Console`, `DaLoP-HTTPS` |
| Docker | `cd deploy/serveur && cp .env.serveur.exemple .env && docker compose up -d --build` | 3 conteneurs + Caddy |

Dans les trois cas :

- les secrets (jeton de l'extension, clé de pseudonymisation, mot de passe de la console) sont
  **générés au premier passage** et ne sont jamais écrasés ensuite ; le mot de passe de la
  console n'est affiché qu'une fois ;
- les services n'écoutent que sur le serveur lui-même (127.0.0.1) ; seul Caddy est exposé ;
- la passerelle est réglée en mode entreprise : `DLP_FAIL_MODE=closed` et
  `DLP_BROWSER_FAIL_MODE=closed` (rien ne part sans analyse si la passerelle tombe).

## Adresses

| Service | Adresse | Qui y accède |
| --- | --- | --- |
| Passerelle (API d'IA, extension, transparence) | `https://<serveur>` | applications, extensions, employés |
| Console | `https://<serveur>:8443` | administrateurs seulement (filtrez au pare-feu) |
| Moteur | `https://<serveur>:8444` | applications qui utilisent les SDK |

## HTTPS

Caddy termine le HTTPS devant les services (`Caddyfile`).

- **Par défaut** (`DALOP_TLS=internal`), Caddy crée sa propre autorité de certification. Son
  certificat racine est dans `data/caddy/pki/authorities/local/root.crt` (Windows :
  `C:\DaLoP-IA\data\caddy\...` ; Docker : volume `caddy-donnees`). Distribuez-le aux postes par
  GPO (*Configuration ordinateur › Paramètres Windows › Paramètres de sécurité › Stratégies de
  clé publique › Autorités de certification racines de confiance*).
- **Avec votre autorité interne** : déposez `dalop.crt` et `dalop.key` dans `certificats/` et
  mettez `DALOP_TLS="/certificats/dalop.crt /certificats/dalop.key"`.
- Sous Linux sans Docker : installez le paquet `caddy`, copiez le `Caddyfile` dans
  `/etc/caddy/` et définissez `DALOP_HOST`, `DALOP_TLS` et
  `DALOP_UPSTREAM_PASSERELLE=127.0.0.1:8090`, `DALOP_UPSTREAM_CONSOLE=127.0.0.1:8070`,
  `DALOP_UPSTREAM_MOTEUR=127.0.0.1:8080` dans l'environnement du service Caddy.

## Configuration

| Installation | Fichier |
| --- | --- |
| Linux | `/etc/dalop-ia/dalop.env` (lisible par root et le compte `dalop` seulement) |
| Windows | `C:\DaLoP-IA\config\dalop.env` (administrateurs et SYSTEM seulement) |
| Docker | `deploy/serveur/.env` |

Après une modification : `sudo systemctl restart dalop-passerelle` (Linux), réexécuter
`installer-windows.ps1` (Windows), `docker compose up -d` (Docker). Les packs de règles de
l'organisation vont dans `/etc/dalop-ia/regles`, `C:\DaLoP-IA\config\regles` ou
`deploy/serveur/regles`.

## Ce qui a été vérifié

- Installation Linux réelle (compte de service, environnement dédié, secrets générés, packs
  vérifiés), services lancés avec la commande des fichiers systemd, accès en HTTPS à travers Caddy
  avec son autorité interne : passerelle, extension (masquage), console (refus sans mot de passe),
  moteur, en-tête HSTS.
- `Caddyfile` validé par Caddy 2.10, `docker-compose.yml` validé par `docker compose config`,
  syntaxe du script Windows vérifiée par PowerShell.
- **Pas encore vérifié** : l'activation par `systemctl` (pas de systemd dans l'environnement de
  test), la construction de l'image Docker (registre Docker inaccessible depuis l'environnement de
  test) et le script Windows sur un vrai Windows Server.

L'extension imposée aux navigateurs et le repérage des outils d'IA sont décrits dans
[deploy/entreprise/README.md](../entreprise/README.md).
