# Contributing to DaLoP IA

*English below · [Version française](#contribuer-à-dalop-ia)*

Thank you for helping protect sensitive data sent to AI tools. Issues, rule packs, code,
documentation and translations are all welcome.

## Before you start

- Read the [Code of Conduct](CODE_OF_CONDUCT.md).
- For anything larger than a small fix, open an issue first so we can agree on the approach.
- **Never put real data in the repository**: no real bank details, phone numbers, ID numbers,
  customer data, logs or secrets — not in code, tests, examples or issues. Use invented values
  in the right format.
- Security problems: do not open a public issue; write to **security@psikalab.space**.

## Contributor License Agreement

Your first pull request triggers a bot asking you to sign the [CLA](CLA.md) by posting a
comment. You keep the copyright in your work. The CLA lets PsikaLab distribute it under the
AGPL **and** in a future enterprise edition, and PsikaLab commits that accepted contributions
stay available here under a free licence.

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .\.venv\Scripts\Activate.ps1
pip install -e "engine[api,dev]" -e gateway -e sdks/python -e admin
python -m pytest
```

Or run the full local deployment, which also runs the smoke tests:
`./deploy/local/deploy.sh` (Linux, macOS) or `.\deploy\local\deploy.ps1` (Windows).

Extension: `node --check extension/*.js`, then load `extension/` unpacked in Chrome and use
http://127.0.0.1:8090/dlp-test/.

## Contributing a rule pack

Rule packs are the easiest and most valuable contribution. Read
[engine/dlp_engine/packs/README.md](engine/dlp_engine/packs/README.md), then:

1. Add or edit a YAML file in `engine/dlp_engine/packs/`.
2. Give every rule at least one `match` example and, ideally, a `no_match` example showing a
   false positive it avoids.
3. Document unconfirmed formats or known limits in the pack `description`.
4. Bump the pack `version`.
5. Run `python -m pytest engine/tests/test_packs.py`.

## Pull requests

- One topic per pull request; describe what changes and how you tested it.
- Add or update tests. CI runs Python tests on Linux and Windows, the extension checks, the PHP
  SDK tests and the local deployment (Bash, Windows PowerShell 5.1 and PowerShell 7).
- New source files start with `SPDX-License-Identifier: AGPL-3.0-or-later` in a comment.
- PowerShell scripts are saved as UTF-8 **with BOM** (needed by Windows PowerShell 5.1).
- Keep the security rules: content is never logged or stored; events carry metadata only.
- User-facing text is in French for now; English versions are welcome.

---

# Contribuer à DaLoP IA

Merci d'aider à protéger les données envoyées aux outils d'IA. Signalements, packs de règles,
code, documentation et traductions sont les bienvenus.

## Avant de commencer

- Lisez le [code de conduite](CODE_OF_CONDUCT.md).
- Pour toute modification importante, ouvrez d'abord un ticket (issue) pour convenir de
  l'approche.
- **Jamais de données réelles dans le dépôt** : ni RIB, ni numéros de téléphone, ni
  identifiants, ni données clients, ni journaux, ni secrets — dans le code, les tests, les
  exemples ou les tickets. Utilisez des valeurs inventées au bon format.
- Failles de sécurité : pas de ticket public ; écrivez à **security@psikalab.space**.

## Accord de contribution (CLA)

À votre première demande de fusion, un robot vous demande de signer le [CLA](CLA.md) par un
commentaire. Vous restez titulaire de vos droits d'auteur. Le CLA permet à PsikaLab de diffuser
votre travail sous AGPL **et** dans une future édition entreprise ; en échange, PsikaLab
s'engage à ce que les contributions acceptées restent disponibles ici sous licence libre.

## Environnement de développement

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux, macOS : source .venv/bin/activate
pip install -e "engine[api,dev]" -e gateway -e sdks/python -e admin
python -m pytest
```

Ou lancez le déploiement local complet, qui exécute aussi les tests de fumée :
`.\deploy\local\deploy.ps1` (Windows) ou `./deploy/local/deploy.sh` (Linux, macOS).

## Proposer un pack de règles

C'est la contribution la plus simple et la plus utile. Lisez
[engine/dlp_engine/packs/README.md](engine/dlp_engine/packs/README.md), puis :

1. Ajoutez ou modifiez un fichier YAML dans `engine/dlp_engine/packs/`.
2. Donnez à chaque règle au moins un exemple `match` et, si possible, un exemple `no_match`
   qui montre un faux positif évité.
3. Indiquez dans `description` les formats non confirmés et les limites connues.
4. Montez la `version` du pack.
5. Lancez `python -m pytest engine/tests/test_packs.py`.

## Demandes de fusion

- Un sujet par demande ; expliquez ce qui change et comment vous l'avez testé.
- Ajoutez ou mettez à jour les tests. La CI exécute les tests Python sous Linux et Windows, les
  vérifications de l'extension, les tests du SDK PHP et le déploiement local (Bash, Windows
  PowerShell 5.1 et PowerShell 7).
- Les nouveaux fichiers source commencent par `SPDX-License-Identifier: AGPL-3.0-or-later` en
  commentaire.
- Les scripts PowerShell sont enregistrés en UTF-8 **avec BOM** (nécessaire pour Windows
  PowerShell 5.1).
- Respectez les règles de sécurité : le contenu n'est jamais journalisé ni stocké ; les
  événements ne contiennent que des métadonnées.
