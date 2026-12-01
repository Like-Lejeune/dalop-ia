# DaLoP IA — mise en ligne sur le VPS

Même démarche que MangaStudio : **tester sur le PC, pousser sur GitHub, puis `git pull` et
`deployer.sh` sur le VPS**. L'instance du VPS sert de démonstration et de pilote :

| Adresse | Rôle |
| --- | --- |
| `https://dalop.psikalab.space/transparence` | écran de transparence |
| `https://dalop.psikalab.space/dlp-test/` | page d'essai de l'extension |
| `https://dalop.psikalab.space` | passerelle utilisée par l'extension des testeurs |
| `https://console.dalop.psikalab.space` | console (mot de passe, et vos adresses IP seulement) |

Réglages de démonstration : relais OpenAI/Anthropic **désactivé** (`DLP_API_PROXY=off`),
extension en mode masquage, appels de l'extension limités à 60 par minute et par adresse.

## 1. Sur le PC (PowerShell), dans `dalop-ia`

Rangez les fichiers livrés : déposez-les avec `MANIFESTE.sha256` dans `a_ranger\`, puis
double-cliquez sur `ranger.bat`. Il doit afficher « Les N fichiers sont à jour ».

Testez en local comme d'habitude :
`powershell -ExecutionPolicy Bypass -File .\deploy\local\deploy.ps1 -WithAdmin`

**Première fois seulement** : créez le dépôt `Like-Lejeune/dalop-ia` sur GitHub (privé tant que
le CLA n'a pas été relu par un avocat), puis :

```powershell
git init -b main
git remote add origin https://github.com/Like-Lejeune/dalop-ia.git
```

À chaque livraison :

```powershell
python verifier_fichiers.py
git add -A
git status          # aucun .env, .env.production, .reg, .pem ni a_ranger ne doit apparaître
git commit -m "DaLoP IA : déploiement VPS"
git push -u origin main
```

## 2. DNS (zone psikalab.space, chez Hostinger)

Deux enregistrements **A** vers l'adresse IP du VPS Contabo :

| Nom | Type | Valeur |
| --- | --- | --- |
| `dalop` | A | IP du VPS |
| `console.dalop` | A | IP du VPS |

Faites-le en premier : la propagation prend de quelques minutes à une heure. `deployer.sh`
vérifie que les deux noms pointent bien vers le VPS avant d'aller plus loin.

## 3. Sur le VPS (compte deploy)

Prérequis, une fois : Docker avec `docker compose`, le compte dans le groupe `docker`, `git`,
et `certbot` puisque nginx tient déjà les ports 80/443 (`sudo apt install certbot`).

```bash
cd /var/www/psikalab
git clone https://github.com/Like-Lejeune/dalop-ia.git && cd dalop-ia
bash vps/deployer.sh          # 1er passage : crée .env.production (secrets générés) et s'arrête
nano .env.production          # CERTBOT_EMAIL, CONSOLE_ALLOW_IPS (votre IP), DLP_PRIVACY_CONTACT
bash vps/deployer.sh          # 2e passage : tout le reste
bash vps/sauvegarde.sh && bash vps/sauvegarde.sh --tester
```

Le second passage :

1. vérifie la configuration et les secrets, puis le DNS ;
2. voit que nginx tient les ports 80/443 et le laisse en place : les conteneurs écoutent en local
   (127.0.0.1:8190 et 8170) et nginx leur relaie les deux sous-domaines. MangaStudio et les autres
   sites du VPS ne sont pas touchés ;
3. construit l'image, vérifie les packs de règles, démarre la passerelle et la console ;
4. écrit `/etc/nginx/sites-available/dalop-ia.conf`, obtient le certificat Let's Encrypt
   (renouvelé automatiquement par certbot) et passe en HTTPS ;
5. fait le contrôle de sécurité : ports locaux, mot de passe de la console, jeton de l'extension,
   relais API désactivé, écran de transparence sans script ;
6. vérifie les deux adresses en HTTPS et programme la sauvegarde de 3 h 15 (MangaStudio garde
   celle de 3 h).

Le mot de passe de la console et le jeton de l'extension sont dans `.env.production`
(`grep -E 'ADMIN_PASSWORD|EXTENSION_TOKEN' .env.production`).

## 4. Juste après

- Ouvrez `https://dalop.psikalab.space/transparence` puis la console.
- Extension : chargez le dossier `extension` dans Chrome, et dans ses réglages mettez la
  passerelle `https://dalop.psikalab.space` et le jeton. Chrome demande l'autorisation d'envoyer
  les messages à ce site : acceptez. Essayez sur `https://dalop.psikalab.space/dlp-test/`, puis sur
  ChatGPT avec des données fictives.
- Pour un prospect, donnez le jeton de démonstration à la personne, pas sur une page publique.

## 5. Mises à jour

```bash
cd /var/www/psikalab/dalop-ia && git pull && bash vps/deployer.sh
```

Le script ne refait que ce qui manque ; les secrets et le certificat sont conservés.

## Sauvegardes

| Commande | Effet |
| --- | --- |
| `bash vps/sauvegarde.sh` | journal d'événements, repérage, `.env.production`, packs (14 gardées dans `~/sauvegardes/dalop-ia`) |
| `bash vps/sauvegarde.sh --tester` | restaure la dernière à part et vérifie que la console la relit en entier |
| `bash vps/sauvegarde.sh --restaurer <archive>` | remet une sauvegarde en service (l'état actuel est sauvegardé avant) |

Les archives contiennent les secrets : elles ne sont lisibles que par vous. Copiez-en
régulièrement une hors du VPS.

## Paquets de règles et modèles signés

PsikaLab construit et signe les mises à jour (packs, modèle GLiNER) ; chaque instance les
vérifie avant de les installer. Rien ne remonte vers PsikaLab.

**Une fois, sur votre PC d'éditeur** (jamais sur le VPS) :

```powershell
python -m dlp_engine.paquets cles C:\PsikaLab\cles-signature
```

Gardez `editeur.key` hors du dépôt et sauvegardé à part : qui l'a peut publier des mises à jour
acceptées par tous vos clients. `editeur.pub` se copie dans `vps/cles/psikalab.pub` (il peut
être versionné).

**À chaque version** :

```powershell
python -m dlp_engine.paquets construire --nom banque-cemac --version 2026.12.0 `
    --packs engine\dlp_engine\packs --mesures resultats\mesure-gliner-XXXX.json `
    --cle C:\PsikaLab\cles-signature\editeur.key --sortie banque-cemac-2026.12.0.dalop
```

Le paquet n'est signé que si chaque règle tient ses exemples. Sur le VPS :

```bash
bash vps/installer-paquet.sh banque-cemac-2026.12.0.dalop   # vérifie, installe, active, redémarre
bash vps/installer-paquet.sh --etat                         # version active
bash vps/installer-paquet.sh --retour                       # version précédente
```

Un paquet modifié, signé par une autre clé, ou qui tente d'écrire hors de son dossier est
refusé. L'écran de transparence affiche la version active.

## Dépannage

```bash
docker compose -f vps/compose.yml --env-file .env.production ps
docker compose -f vps/compose.yml --env-file .env.production logs --tail 50 passerelle
sudo nginx -t && sudo tail -20 /var/log/nginx/error.log
```

Si les ports 80/443 sont un jour libres (pas de nginx), `deployer.sh` démarre Caddy à la place,
qui fait lui-même le HTTPS.
