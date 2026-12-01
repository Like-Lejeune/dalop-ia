# DaLoP IA en entreprise : extension imposée et repérage des outils d'IA

Deux mesures pour que la protection ne dépende pas de la bonne volonté de chacun :

1. **L'extension est imposée** aux navigateurs Chrome et Edge des postes : l'employé ne peut ni
   la désactiver, ni la supprimer, ni changer sa passerelle. Chaque poste se signale toutes les
   5 minutes ; la console montre ceux qui se sont tus.
2. **Les outils d'IA utilisés sur le réseau sont repérés** à partir des journaux DNS, proxy ou
   pare-feu, y compris ceux que l'extension ne couvre pas (applications de bureau, API,
   traducteurs...).

Prérequis : DaLoP IA installé sur un serveur en HTTPS ([deploy/serveur/README.md](../serveur/README.md)).

## 1. Imposer l'extension (Chrome et Edge)

Chrome et Edge n'installent d'office une extension hors de leur boutique que sur des postes
**joints à un domaine Active Directory** ou **gérés** (Intune, Chrome Enterprise Core). Sur un
poste non géré, l'installation reste manuelle.

### Préparer le paquet (une fois par version)

1. Sur un poste d'administration, empaquetez le dossier `extension` :
   `"C:\Program Files\Google\Chrome\Application\chrome.exe" --pack-extension=C:\chemin\dalop-ia\extension`
   Cela produit `extension.crx` et `extension.pem`. **Gardez `extension.pem` en lieu sûr** : il
   fixe l'identifiant de l'extension ; les versions suivantes doivent être empaquetées avec
   `--pack-extension-key=extension.pem`.
2. Relevez l'identifiant (32 lettres) : glissez le `.crx` dans `chrome://extensions` en mode
   développeur, ou lisez-le dans le message d'erreur si l'installation est refusée.
3. Publiez sur un serveur web interne en HTTPS : le `.crx` et un `update.xml` fait à partir de
   [update.xml.modele](update.xml.modele) (identifiant, adresse du `.crx`, version de
   `extension/manifest.json`).

### Générer et déployer les stratégies

```powershell
.\deploy\entreprise\generer-strategies.ps1 -ExtensionId <identifiant> `
    -UpdateUrl https://intranet.example/dalop/update.xml `
    -GatewayUrl https://dalop.intranet.example -Token <DLP_EXTENSION_TOKEN> -FailMode closed `
    -ConsoleUrl https://dalop.intranet.example:8443
```

Le script écrit `dalop-chrome.reg` et `dalop-edge.reg`. Importez-les par GPO
(*Configuration ordinateur › Préférences › Paramètres Windows › Registre*) ou avec Intune.
Ils contiennent :

| Clé | Effet |
| --- | --- |
| `ExtensionInstallForcelist` | installation forcée, désactivation et suppression impossibles |
| `3rdparty\extensions\<id>\policy\gatewayUrl` | passerelle du réseau interne (HTTPS obligatoire) |
| `...\token` | jeton de l'extension : plus rien à coller sur les postes |
| `...\failMode` | `closed` : si la passerelle ne répond pas, l'envoi est bloqué |
| `...\notify`, `consoleUrl` | notifications, lien vers la console |

Si votre GPO utilise déjà `ExtensionInstallForcelist`, changez le numéro de la valeur (`"1"`)
pour ne pas écraser une autre extension. Les fichiers `.reg` contiennent le jeton : traitez-les
comme un secret.

**Vérifier sur un poste** : `chrome://policy` (ou `edge://policy`) doit afficher
`ExtensionInstallForcelist` et, sous l'extension, les réglages imposés ; dans les réglages de
l'extension, ces champs sont grisés.

### Ce que voit l'administrateur

Dans la console, section **Postes équipés** : chaque poste (identifiant tiré au hasard, pas le
nom de la machine), son dernier signal, sa version, et si ses réglages sont imposés. Un poste
**silencieux depuis plus de 15 minutes** apparaît en tête : extension retirée, navigateur fermé
ou poste éteint, passerelle injoignable depuis ce poste.

## 2. Repérer les outils d'IA utilisés

```bash
python -m dlp_admin.discovery /var/log/squid/access.log dns-export.log --out /var/lib/dalop-ia/discovery.json
```

Sous Windows : `C:\DaLoP-IA\venv\Scripts\python.exe -m dlp_admin.discovery C:\Logs\dns.log --out C:\DaLoP-IA\data\discovery.json`.

- **Journaux acceptés**, mélangés si besoin : journal d'accès Squid, journal de débogage du
  serveur DNS Windows, et toute ligne de texte ou CSV contenant un nom de domaine (pare-feu,
  pfSense, Unbound, exports SIEM).
- **Catalogue** : [admin/dlp_admin/catalogue/services-ia.yaml](../../admin/dlp_admin/catalogue/services-ia.yaml),
  28 services (assistants, API, code, traduction, transcription...), chacun marqué « couvert » ou
  non par l'extension. Ouvert aux contributions comme les packs de règles.
- **Résultat** : la console affiche la section **Outils d'IA repérés sur le réseau** — service,
  nombre de postes, requêtes, couvert ou non — et la liste des domaines suspects absents du
  catalogue (« ai », « gpt », « chat »... dans le nom), à examiner.
- **Vie privée** : seuls les noms de domaine et l'adresse du poste sont lus. Les adresses sont
  pseudonymisées avec `DLP_USER_HASH_KEY` ; le contenu des échanges n'est jamais lu.
- **Automatiser** : une tâche planifiée (cron ou Planificateur de tâches) qui relance la commande
  chaque nuit sur les journaux de la veille.

Ce que vous en faites : bloquer au pare-feu ou au DNS les services non autorisés, et faire passer
les usages autorisés par le navigateur équipé ou la passerelle API.

## Ce qui a été vérifié

- Dans Chrome, avec des réglages imposés par une stratégie : champs grisés dans les réglages,
  passerelle distante en HTTPS (masquage réussi), signal de présence reçu et marqué « imposé »,
  puis passerelle arrêtée : l'envoi est **bloqué** et l'employé prévenu.
- Script `generer-strategies.ps1` exécuté (PowerShell 7) ; fichiers `.reg` produits en UTF-16 ;
  refus d'une passerelle non HTTPS.
- Analyseur de journaux testé sur des extraits Squid, DNS Windows et génériques.
- **Pas encore vérifié** : l'installation forcée sur un poste Windows joint à un domaine, et
  l'analyse de vrais journaux d'entreprise (volumes, formats exacts).
