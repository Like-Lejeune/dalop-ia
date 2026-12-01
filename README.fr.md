# DaLoP IA

*[English](README.md) · Français*

**DaLoP IA** (Data Loss Prevention pour l'IA) protège les données sensibles que les employés
envoient aux assistants d'IA (ChatGPT, Claude, Gemini, Copilot…). Il détecte et **masque** les
RIB CEMAC, IBAN, numéros mobile money, NIU, CNI, cartes bancaires et secrets techniques avant
qu'ils ne quittent l'organisation. **Toute l'analyse tourne chez vous** : aucun texte n'est
envoyé à un service externe, et le journal ne contient jamais de contenu.

Logiciel libre (AGPL-3.0) développé par **PsikaLab**, pensé d'abord pour les institutions de
microfinance, banques, cliniques et ONG d'Afrique centrale, et utilisable par toute organisation
qui veut garder la maîtrise de ses données.

## Ce que fait DaLoP IA

- **Moteur 100 % local** : règles avec validateurs (clé RIB, IBAN, Luhn), contexte, couche
  d'IA locale optionnelle (GLiNER).
- **Packs de règles ouverts** en YAML (finance CEMAC, mobile money, identité Cameroun,
  secrets…), relisibles par un auditeur ou un régulateur, testés automatiquement ; vos formats
  internes (matricules) dans vos propres packs.
- **Masquage par défaut** : l'assistant reçoit `[TELEPHONE_1]` au lieu du numéro.
- **Aucun contenu stocké** : le journal ne contient que des métadonnées (types, nombres,
  décision, identifiant pseudonymisé).
- **Écran de transparence** pour les employés : ce qui est contrôlé, ce qui est enregistré,
  ce qui ne l'est jamais.
- Trois points d'entrée : **extension navigateur** (Chrome, Edge), **passerelle API**
  compatible OpenAI et Anthropic (streaming compris), **SDK** Python et PHP / Laravel.

| Dossier | Rôle |
| --- | --- |
| `engine/dlp_engine/packs/` | Packs de règles ouverts (YAML) — [format et contribution](engine/dlp_engine/packs/README.md) |
| `engine/dlp_engine/layers/rules/` | Couche 1 : chargement des packs, validateurs (clé RIB, IBAN, Luhn), contexte |
| `engine/dlp_engine/layers/ner/` | Couche 2 : détecteur GLiNER (optionnel) |
| `engine/dlp_engine/fusion.py`, `redaction.py`, `pipeline.py` | Fusion des couches, score de risque, masquage réversible |
| `engine/dlp_engine/api/` | API du moteur : `/v1/scan`, `/v1/redact`, `/v1/restore`, `/health` |
| `gateway/dlp_gateway/` | Passerelle : OpenAI et Anthropic, masquage aller, restauration retour, streaming ; route de l'extension ; écran de transparence |
| `extension/` | Extension Chrome/Edge : masque les données avant l'envoi sur ChatGPT, Claude… |
| `admin/dlp_admin/` | Console simple (optionnelle) : analyse visuelle des événements |
| `sdks/python/`, `sdks/php/` | SDK Python (`dlp_sdk`) et PHP sans dépendance + intégration Laravel |
| `ml/synthetic/`, `ml/eval/` | Corpus camerounais fictif annoté ; banc d'essai (précision, rappel, latence) |
| `deploy/` | Déploiement local automatisé (Windows PowerShell, Bash) et tests de fumée |
| `engine/dlp_engine/paquets.py`, `ml/mesurer_gliner.py` | Paquets de règles et modèles signés (Ed25519), installés et vérifiés chez le client ; kit de mesure de GLiNER |
| `vps/`, `DEPLOIEMENT.md` | Instance de démonstration sur le VPS : `git pull && bash vps/deployer.sh` (nginx + certbot, sauvegardes testées) — [guide](DEPLOIEMENT.md) |
| `deploy/serveur/` | Installation sur un serveur : services Windows (WinSW), systemd, Docker, HTTPS par Caddy — [guide](deploy/serveur/README.md) |
| `deploy/entreprise/` | Extension imposée par GPO/Intune, signal de présence, repérage des outils d'IA dans les journaux réseau — [guide](deploy/entreprise/README.md) |

## Déploiement local automatisé

Une commande installe, teste, démarre et vérifie tout de bout en bout
(détails : [deploy/README.md](deploy/README.md)) :

```powershell
powershell -ExecutionPolicy Bypass -File .\deploy\local\deploy.ps1   # Windows
./deploy/local/deploy.sh                                               # Linux / VPS
```

Avec la console d'analyse visuelle et des données de démonstration :
`.\deploy\local\deploy.ps1 -WithAdmin -DemoData`, puis http://127.0.0.1:8070.

Pour protéger vos propres demandes faites dans ChatGPT, Claude… depuis le navigateur :
installez l'extension (voir [extension/README.md](extension/README.md)). L'écran de transparence
est sur http://127.0.0.1:8090/transparence.

## Installation manuelle (Windows / PowerShell, sans Docker)

Prérequis : Python 3.11 ou plus récent (PHP 8.1+ pour le SDK PHP).

```powershell
cd dalop-ia
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e "engine[api,dev]" -e gateway -e sdks/python -e admin
python -m pytest
```

Si PowerShell refuse d'activer l'environnement :
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Moteur de détection

```powershell
uvicorn dlp_engine.api.main:app --reload --port 8080
```

Documentation interactive : http://localhost:8080/docs

```powershell
$body = @{
  content = "Virer 2 500 000 FCFA à Jean Mbarga, tél +237 677 12 34 56"
  options = @{ return_redacted = $true }
} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8080/v1/scan -Method Post -ContentType "application/json; charset=utf-8" -Body $body
```

## Passerelle LLM

La passerelle se place entre vos applications et le fournisseur d'IA. Les applications ne
changent que leur URL de base ; le fournisseur ne reçoit que des jetons (`[TELEPHONE_1]`…),
et l'application reçoit la réponse avec les vraies valeurs, y compris en streaming.

```powershell
$env:DLP_BLOCK_TYPES = "SECRET,CARD_NUMBER"   # types qui bloquent la requête (les autres sont masqués)
uvicorn dlp_gateway.app:app --port 8090
```

Côté application :

```python
from openai import OpenAI
from anthropic import Anthropic

openai = OpenAI(base_url="http://localhost:8090/openai/v1")        # clé OpenAI habituelle
claude = Anthropic(base_url="http://localhost:8090/anthropic")     # clé Anthropic habituelle
```

En-têtes optionnels (jamais transmis au fournisseur) : `X-DLP-User` (pseudonymisé dans les
événements) et `X-DLP-App` (nom de l'application).

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `DLP_MODE` | `enforce` | `monitor` = tout laisser passer, journaliser seulement (phase de rodage) |
| `DLP_BLOCK_TYPES` | `SECRET` | Types qui bloquent la requête (réponse 403 au format du fournisseur) |
| `DLP_MIN_SCORE` | `0.5` | Score minimum pour agir |
| `DLP_FAIL_MODE` | `closed` | Si le moteur échoue : `closed` refuse la requête, `open` la laisse passer |
| `DLP_USER_HASH_KEY` | vide | Clé HMAC pour pseudonymiser `X-DLP-User` ; sans clé, l'identifiant n'est pas remonté |
| `DLP_EVENTS_FILE` | vide | Fichier des événements (JSON, une ligne chacun) ; vide = sortie standard |
| `DLP_OPENAI_UPSTREAM` | `https://api.openai.com` | URL du fournisseur (Azure OpenAI, proxy…) |
| `DLP_ANTHROPIC_UPSTREAM` | `https://api.anthropic.com` | Idem pour Anthropic |
| `DLP_RULES_DIR` | vide | Dossier de packs de règles propres à l'organisation |
| `DLP_EXTENSION_TOKEN` | vide | Jeton partagé avec l'extension ; vide = route navigateur désactivée |
| `DLP_BROWSER_MODE` | `mask` | Extension : `mask` (masquer avant l'envoi) ou `observe` (signaler) |
| `DLP_ORG_NAME`, `DLP_PRIVACY_CONTACT` | vides | Affichés sur l'écran de transparence |

Formats pris en charge : OpenAI Chat Completions et Responses, Anthropic Messages, avec ou
sans streaming. Les autres routes (`GET /models`…) sont relayées telles quelles.

## Console simple

```powershell
$env:DLP_EVENTS_FILE = "chemin\vers\events.jsonl"   # journal écrit par la passerelle
$env:DLP_ADMIN_PASSWORD = "un-mot-de-passe-solide"    # obligatoire
uvicorn dlp_admin.app:create_app --factory --port 8070
python -m dlp_admin.demo --out events-demo.jsonl --days 14   # données fictives pour essayer
```

Tableau de bord protégé par mot de passe, sans ressource externe. API JSON réutilisable
(future console Laravel) : `GET /api/summary` et `GET /api/events`, avec les filtres
`period` (`24h`, `7d`, `30d`, `all`), `app`, `provider`, `action`.

## SDK Python

```python
from dlp_sdk import DLPClient

dlp = DLPClient("http://localhost:8080")
result = dlp.scan("Virer 50 000 FCFA au 699 12 34 56", app="crm")

with dlp.protect() as p:                     # jetons cohérents sur toute la conversation
    safe = p.redact(prompt)
    print(p.restore(appeler_mon_llm(safe)))  # restauration en local, sans réseau
```

## SDK PHP / Laravel

Sans dépendance (extension cURL). Dans un projet Laravel, ajouter le dépôt local au
`composer.json` de l'application :

```json
"repositories": [{ "type": "path", "url": "../dalop-ia/sdks/php" }]
```

puis `composer require psikalab/dalop-sdk:@dev` et `DLP_URL=http://localhost:8080` dans le `.env`.

```php
use Dlp\Sdk\Laravel\Facades\Dlp;

$result = Dlp::scan($texte, app: 'ranya');
$session = Dlp::protect();
$safe = $session->redact($prompt);
$reponse = $session->restore(appelerMonLlm($safe));
$session->clear();
```

Tests : `php sdks/php/tests/run.php` (avec `$env:DLP_URL = "http://localhost:8080"` pour
tester aussi contre le moteur lancé).

## Générer le corpus et mesurer

```powershell
python -m ml.synthetic.generate --n 5000 --seed 42 --out-dir data/synth
python -m ml.eval.benchmark --data data/synth/test.jsonl --detector rules --out results/rules.json
```

## Activer et mesurer la couche 2 (GLiNER)

```powershell
pip install -e "engine[ner]"
python -m ml.eval.benchmark --data data/synth/test.jsonl --detector gliner --model urchade/gliner_multi_pii-v1 --out results/gliner_multi.json
python -m ml.eval.benchmark --data data/synth/test.jsonl --detector rules+gliner --out results/rules_gliner.json
```

Le premier lancement télécharge le modèle depuis Hugging Face (environ 1 Go avec PyTorch).
Pour comparer GLiNER2-PII, passer son identifiant Hugging Face dans `--model` après avoir
vérifié sa licence et sa compatibilité avec la bibliothèque `gliner`.

Pour l'API et la passerelle : `$env:DLP_ENABLE_NER = "1"` avant `uvicorn`.

## À valider avant production

- Masquage dans l'extension : testé sur la page d'essai, à vérifier sur chaque site réel
  (ChatGPT, Claude, Gemini…), dont les interfaces changent souvent.
- Calcul de la clé RIB CEMAC (supposé identique au RIB français, modulo 97) : à tester sur de vrais RIB anonymisés.
- Formats NIU et CNI, préfixes mobiles par opérateur : déduits de l'usage, à confirmer.
- Les scores du banc d'essai sur la couche 1 sont trop optimistes : le générateur et les règles
  partagent les mêmes formats. Il faut un jeu de test construit à partir de vrais textes
  (anonymisés) pour mesurer la performance réelle.
- Sans la couche 2, les noms de personnes ne sont pas masqués.
- Moteur et passerelle n'ont pas encore d'authentification : à n'exposer que sur le réseau
  interne en attendant le mTLS prévu dans l'architecture.

## Règle de sécurité

Ni le moteur ni la passerelle ne journalisent le contenu analysé : les événements ne
contiennent que des types, des nombres et des scores. `/v1/scan` ne renvoie que positions et
types ; seul `/v1/redact` renvoie la table de correspondance, gardée en mémoire le temps
d'une requête par la passerelle et les SDK.

## Open core : ce qui est libre, ce qui sera commercial

DaLoP IA suit un modèle **open core** :

- **Libre (ce dépôt, AGPL-3.0)** : moteur, packs de règles, passerelle, extension, écran de
  transparence, console simple, SDK, déploiement local. Tout ce qu'il faut pour protéger une
  organisation et pour vérifier ce que fait l'outil.
- **DaLoP IA Entreprise (dépôt privé, plus tard)** : console multi-sites et multi-organisations,
  déploiement imposé par GPO, haute disponibilité, rapports de conformité, support et
  formation. C'est ce qui fait vivre le projet ouvert.

La licence AGPL-3.0 impose à quiconque modifie DaLoP IA et le propose comme service en ligne de
publier ses modifications. Pour pouvoir proposer aussi l'édition entreprise, PsikaLab demande
aux contributeurs de signer un accord de contribution ([CLA.md](CLA.md)) ; en échange, PsikaLab
s'engage à ce que toute contribution acceptée reste disponible ici sous licence libre.

## Contribuer

Les contributions sont bienvenues, en particulier les **packs de règles** pour d'autres pays et
secteurs. Lisez [CONTRIBUTING.md](CONTRIBUTING.md) et le [code de conduite](CODE_OF_CONDUCT.md).

## Licence

Copyright © 2026 PsikaLab. Distribué sous la licence GNU Affero General Public License,
version 3 ou ultérieure (`AGPL-3.0-or-later`) : voir [LICENSE](LICENSE).
