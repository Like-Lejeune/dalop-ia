# DaLoP IA — déploiement local automatisé

Une commande installe tout, lance les tests, démarre les services et vérifie de bout en
bout que DaLoP IA fonctionne. Aucun Docker nécessaire, aucune clé d'API : par défaut,
un fournisseur d'IA simulé remplace OpenAI et Anthropic, et rien ne sort de la machine.

## Windows (PowerShell)

Prérequis : Python 3.11+ ([python.org](https://www.python.org/downloads/), cocher « Add python.exe
to PATH »). PHP est optionnel (tests du SDK PHP, par exemple celui de XAMPP).

Depuis la racine du dépôt :

```powershell
powershell -ExecutionPolicy Bypass -File .\deploy\local\deploy.ps1
```

`-ExecutionPolicy Bypass` évite le blocage des scripts téléchargés, pour cette commande
uniquement. Autre solution, une fois pour toutes :
`Get-ChildItem -Recurse .\deploy | Unblock-File`, puis `.\deploy\local\deploy.ps1`.

| Commande | Rôle |
| --- | --- |
| `.\deploy\local\deploy.ps1` | Déploie (ou redéploie : arrête d'abord l'ancienne version) |
| `.\deploy\local\deploy.ps1 -WithAdmin -DemoData` | Idem, avec la console d'analyse visuelle remplie de 14 jours de données fictives |
| `.\deploy\local\status.ps1` | État des services + 5 derniers événements de sécurité |
| `.\deploy\local\stop.ps1` | Arrête tout |

Options de `deploy.ps1` : `-SkipTests` (pas de pytest), `-NoSmoke` (pas de tests de fumée),
`-WithAdmin` (console d'administration), `-DemoData` (console + données fictives),
`-WithNer` (active GLiNER, ~1 Go téléchargé au premier lancement), `-Fresh` (recrée `.venv`).

## Linux, macOS, VPS de recette (Bash)

```bash
./deploy/local/deploy.sh      # options : --skip-tests --no-smoke --with-admin --demo-data --with-ner --fresh
./deploy/local/status.sh
./deploy/local/stop.sh
```

Sur Debian/Ubuntu : `sudo apt install python3-venv` si la création de `.venv` échoue.

## Ce que fait le déploiement

1. Vérifie Python 3.11+ ; crée `deploy/local/.env` depuis `.env.example` au premier lancement.
2. Arrête le déploiement précédent. Si un port est pris par **un autre programme**, s'arrête
   avec un message clair, sans jamais toucher à ce programme.
3. Crée ou met à jour `.venv` à la racine et installe moteur, passerelle et SDK Python.
4. Lance les tests automatiques (`pytest`) ; s'ils échouent, rien n'est démarré.
5. Démarre le fournisseur simulé (port 9000), le moteur (8080) et la passerelle (8090),
   et attend qu'ils répondent. Si un service plante, affiche la fin de son journal et
   arrête les autres.
6. Lance les tests de fumée avec les **SDK officiels OpenAI et Anthropic** :

| Contrôle | Vérifie |
| --- | --- |
| Moteur | Répond, détecte et masque un téléphone, un montant, un e-mail |
| Passerelle | Répond ; une clé AWS est bloquée (403) et n'atteint jamais le fournisseur |
| OpenAI / Anthropic | Réponse restaurée, avec et sans streaming (jetons coupés entre deux morceaux) |
| Fournisseur | N'a reçu que des jetons, aucune valeur en clair |
| Événements | Écrits dans le journal, sans aucune valeur sensible |
| Navigateur | La route de l'extension refuse les appels sans jeton ; masque les données (ou les signale en mode observation) ; page d'essai disponible |
| Transparence | L'écran des employés (`/transparence`) répond et annonce les packs et types protégés |
| Console (si activée) | Refuse l'accès sans mot de passe ; ses chiffres correspondent exactement au journal ; aucune valeur en clair |
| SDK PHP | Tests unitaires + tests contre le moteur déployé (si PHP est installé) |

Code de sortie : 0 si tout passe, 1 sinon (utilisable dans un script ou une CI).

## Configuration

Modifier `deploy/local/.env` (créé au premier lancement, ignoré par Git), puis relancer
`deploy.ps1`. Les plus utiles :

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `DLP_ENGINE_PORT`, `DLP_GATEWAY_PORT`, `DLP_FAKE_PROVIDER_PORT` | 8080, 8090, 9000 | Ports |
| `DLP_MODE` | `enforce` | `monitor` pour journaliser sans rien bloquer ni masquer |
| `DLP_BLOCK_TYPES` | `SECRET,CARD_NUMBER` | Types qui bloquent la requête |
| `DLP_OPENAI_UPSTREAM`, `DLP_ANTHROPIC_UPSTREAM` | vides | Vides = fournisseur simulé ; `https://api.openai.com` etc. pour les vrais |
| `DLP_ENABLE_ADMIN`, `DLP_ADMIN_PORT` | 0, 8070 | Console d'administration (équivaut à `-WithAdmin`) |
| `DLP_ADMIN_USER`, `DLP_ADMIN_PASSWORD` | admin, `change-moi-admin` | Accès à la console : **changez le mot de passe** |
| `DLP_BROWSER_MODE` | `mask` | Extension : `mask` remplace les données par des jetons avant l'envoi, `observe` signale seulement |
| `DLP_RULES_DIR` | `deploy/local/regles` | Packs de règles propres à l'organisation (matricules, codes internes) |
| `DLP_ORG_NAME`, `DLP_PRIVACY_CONTACT` | vides | Nom et contact affichés sur l'écran de transparence |

Avec les vrais fournisseurs, les tests de fumée se limitent aux contrôles qui n'appellent
pas l'IA (aucun coût, aucune donnée envoyée). Testez ensuite avec votre application, en
pointant son URL de base sur la passerelle.

## Extension navigateur

Le déploiement génère au premier lancement un jeton partagé (`DLP_EXTENSION_TOKEN`, enregistré
dans `deploy/local/.env`) et l'affiche à la fin. Chargez le dossier `extension/` dans Chrome ou
Edge (mode développeur), collez ce jeton dans ses réglages, puis essayez sur la page d'essai
http://127.0.0.1:8090/dlp-test/ ou directement sur ChatGPT / Claude. Par défaut, l'extension
**masque** les données sensibles avant l'envoi. Détails :
[extension/README.md](../extension/README.md).

## Règles propres à votre organisation

Les packs de règles ouverts (RIB CEMAC, IBAN, mobile money, NIU, CNI, secrets…) sont livrés avec
le moteur. Pour vos formats internes (matricules, numéros de dossier), copiez
`deploy/local/regles/matricules-internes.yaml.exemple` en `matricules-internes.yaml` dans le même
dossier, adaptez les motifs et relancez le déploiement. Les exemples écrits dans le pack sont
vérifiés au démarrage : une règle qui ne fait pas ce qu'elle annonce empêche le démarrage avec un
message clair. Ces fichiers ne sont pas versionnés. Format complet :
[engine/dlp_engine/packs/README.md](../engine/dlp_engine/packs/README.md).

## Écran de transparence

http://127.0.0.1:8090/transparence montre aux employés le mode actif, les données protégées, les
règles chargées, les sites concernés, ce qui est enregistré et ce qui ne l'est jamais. Il est
calculé à partir de la configuration réelle. L'extension l'ouvre à l'installation.

## Console d'administration (optionnelle)

Avec `-WithAdmin`, ouvrez http://127.0.0.1:8070 (identifiants de `deploy/local/.env`). La console
lit le journal d'événements de la passerelle et affiche, pour la période et les filtres choisis
(application, fournisseur, action) :

- les indicateurs : requêtes analysées, part avec données sensibles, masquées, bloquées, temps
  d'analyse, avec la comparaison à la période précédente ;
- l'activité par heure (24 h) ou par jour (7 j, 30 j, tout), empilée par action ;
- les types de données détectés, la répartition par application ;
- les utilisateurs à surveiller (identifiants pseudonymisés) et les derniers événements.

Chaque graphique a sa vue tableau (« Voir les données ») et une infobulle au survol ou au
clavier. Aucune ressource externe : la console fonctionne sans Internet. Elle n'affiche que
des métadonnées : types, nombres, actions, jamais le contenu analysé.

Pour la découvrir avec des données réalistes : `-DemoData` ajoute 14 jours d'événements fictifs
(marqués `"demo": true`), effacés au déploiement suivant.

## Fichiers produits

```text
.venv/                              environnement Python (racine du dépôt)
deploy/local/.env                   votre configuration
deploy/local/regles/*.yaml          vos packs de règles internes (non versionnés)
deploy/local/.run/pids/*.pid        processus en cours
deploy/local/.run/logs/*.log        journaux de chaque service
deploy/local/.run/logs/events.jsonl événements de sécurité (métadonnées seulement)
```

## Avant la production

Ce déploiement sert aux tests : services sur 127.0.0.1, pas d'authentification, pas de
démarrage automatique au redémarrage de la machine. La production demande en plus le mTLS
entre composants, un service système (systemd ou service Windows) et une vraie gestion des
secrets.
