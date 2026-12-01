# Rule packs — DaLoP IA

*Version française plus bas.*

A **rule pack** is a YAML file that teaches the DaLoP IA engine to recognise one family of
sensitive data (CEMAC bank details, Cameroonian IDs, mobile money numbers, API keys…).
Packs are plain text so that banks, microfinance institutions, auditors and regulators can
read, review and improve them without touching Python.

| Pack | Covers |
|---|---|
| `cemac-finance` | CEMAC RIB (with key check), IBAN (mod 97), card numbers (Luhn), FCFA amounts |
| `cameroun-mobile-money` | Cameroonian mobile numbers (MTN, Orange, Nexttel prefixes) |
| `cameroun-identite` | NIU (taxpayer ID), national ID card number |
| `contact` | E-mail addresses |
| `secrets-techniques` | Cloud and AI API keys, tokens, private keys, passwords, connection strings |

Organisation-specific packs (staff IDs, internal file numbers) go in the folder pointed to by
`DLP_RULES_DIR` (by default `deploy/local/regles`) and never leave your premises.
See `deploy/local/regles/matricules-internes.yaml.exemple`.

Field reference, validators and contribution rules are below, in French (the project's
working language); the YAML keys themselves are English.

---

# Packs de règles — DaLoP IA

Un **pack** est un fichier YAML qui apprend au moteur à reconnaître une famille de données
sensibles. Il est lisible et relisible sans connaître Python.

## Où sont les packs

- `engine/dlp_engine/packs/` : les packs ouverts, livrés avec le moteur (licence AGPL-3.0).
- Le dossier `DLP_RULES_DIR` (par défaut `deploy/local/regles`) : les packs **propres à votre
  organisation**. Ils sont chargés en plus des packs intégrés et ne sont pas versionnés.

Au démarrage, le moteur valide chaque pack. Pour vos packs, il **exécute aussi leurs
exemples** : si un exemple ne donne pas le résultat annoncé, le moteur refuse de démarrer et
dit lequel. Une règle cassée ne passe donc jamais en silence.

## Structure d'un pack

```yaml
id: interne-ace                 # minuscules, chiffres, - et _ (unique)
name: Identifiants internes
version: 1.0.0
description: Ce que couvre le pack, et ses limites connues.
maintainers: [Service informatique]

recognizers:
  - id: matricule_agent         # unique dans tous les packs chargés
    entity_type: MATRICULE_AGENT
    label: Matricule agent      # affiché dans la console, l'extension et l'écran de transparence
    redaction_label: MATRICULE  # obligatoire pour un nouveau type → [MATRICULE_1]
    severity: high              # critical | high | medium | low
    pattern: '(?<![A-Z0-9])(?P<value>AGT-\d{5})(?![0-9])'
    score: 0.9
    examples:
      match:
        - text: "Dossier suivi par AGT-00412"
          value: AGT-00412
      no_match:
        - "AGT-12 est incomplet"
```

### Champs d'un reconnaisseur

| Champ | Obligatoire | Rôle |
|---|---|---|
| `id` | oui | Identifiant de la règle (minuscules, chiffres, `-`, `_`). |
| `entity_type` | oui | Type de donnée, en MAJUSCULES. Réutilisez un type existant (`CM_RIB`, `IBAN`, `CARD_NUMBER`, `CM_PHONE`, `CM_NIU`, `CM_CNI`, `EMAIL`, `AMOUNT`, `SECRET`…) ou créez-en un. |
| `label` | oui | Libellé lisible par un humain. |
| `pattern` | oui | Expression régulière Python. Elle **doit** contenir un groupe `(?P<value>...)` : c'est la partie masquée. Mettez-la entre apostrophes simples. |
| `redaction_label` | pour un nouveau type | 2 à 20 lettres majuscules sans accent ; donne le jeton `[LIBELLE_1]`. |
| `severity` | non | Gravité ; par défaut celle du type. |
| `score` | non | Confiance de base entre 0 et 1 (défaut 0.8). Seuil de détection : 0.5. |
| `ignore_case` | non | `true` pour ignorer la casse. |
| `validator` | non | Contrôle de cohérence appliqué à la valeur (voir plus bas). |
| `shrink_on_fail` | non | Si la validation échoue, réessaie en retirant des groupes de chiffres en fin de valeur. |
| `detail` | non | Information complémentaire calculée (voir plus bas). |
| `kind` | non | Sous-catégorie libre (ex. `aws_key`), utile pour les secrets. |
| `context` | non | Mots qui renforcent ou affaiblissent la détection (voir plus bas). |
| `examples` | fortement conseillé | Phrases qui doivent / ne doivent pas déclencher la règle. Testées automatiquement. |

### Contexte

```yaml
context:
  positive: [rib, compte, virement]   # cherchés avant la valeur (fenêtre) et juste après
  negative: [exemple, test]           # cherchés avant la valeur
  required: true                      # sans mot positif, rien n'est détecté
  window: 40                          # taille de la fenêtre avant la valeur (caractères)
  boost: 0.15                         # ajouté au score si un mot positif est trouvé
  penalty: 0.4                        # retiré au score si un mot négatif est trouvé
```

La comparaison ignore les accents et la casse. Les mots de 3 lettres ou moins doivent être des
mots entiers (« om » ne correspond pas à « nom »).

### Validateurs disponibles

| Nom | Contrôle |
|---|---|
| `rib_cemac` | Clé RIB CEMAC (formule à confirmer sur des RIB réels anonymisés) |
| `iban` | Contrôle modulo 97 et longueur par pays |
| `card_number` | Longueur de carte + algorithme de Luhn |
| `luhn` | Algorithme de Luhn seul |
| `cm_mobile` | Numéro mobile camerounais avec un préfixe d'opérateur connu |

### Détails disponibles

| Nom | Ajoute |
|---|---|
| `cm_mobile_operator` | L'opérateur probable (MTN, Orange, Nexttel) d'après le préfixe |

Un nouveau validateur ou détail s'ajoute dans `layers/rules/validators.py`
(dictionnaires `VALIDATORS` et `DETAILS`), avec ses tests.

## Contribuer à un pack ouvert

1. Une règle = au moins un exemple `match`, et idéalement un exemple `no_match` qui montre
   un faux positif évité.
2. **Jamais de vraies données** dans les exemples : numéros inventés, mais au bon format
   (et avec une clé valide si un validateur est utilisé).
3. Indiquez dans `description` les formats non confirmés ou les limites connues.
4. Montez `version` (1.0.0 → 1.1.0 pour une règle ajoutée, 1.0.1 pour une correction).
5. Lancez `python -m pytest engine/tests/test_packs.py` : chaque exemple de chaque pack est
   vérifié.

Voir aussi `CONTRIBUTING.md` à la racine du dépôt.
