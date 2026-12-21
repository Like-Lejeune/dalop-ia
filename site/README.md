# Site vitrine DaLoP IA

Site statique bilingue (français à la racine, anglais dans `en/`), sans dépendance, sans cookie ni traceur. Les polices (Space Grotesk, Inter, JetBrains Mono, licence SIL OFL) sont hébergées avec le site.

## Modifier le contenu

Le texte de toutes les pages est dans `construire.py`. Après une modification :

```bash
python3 site/construire.py
```

Les fichiers `*.html` et `en/*.html` sont régénérés. Ne les modifiez pas à la main : ils seraient écrasés.

## Mettre en ligne

Copiez le dossier `site/` tel quel (sans `construire.py` ni ce README si vous préférez) à la racine d'un hébergement web.

- **Hostinger** : gestionnaire de fichiers, dossier `public_html` du sous-domaine choisi.
- **VPS avec nginx** : par exemple dans `/var/www/psikalab/dalop-site`, avec un bloc `server` dont la racine pointe sur ce dossier.

Le sous-domaine `dalop.psikalab.space` est déjà prévu pour la passerelle dans `vps/deployer.sh`. Choisissez donc un autre nom pour le site, par exemple `dalop-ia.psikalab.space`, ou bien réservez `dalop.psikalab.space` au site et déplacez la passerelle (par exemple sur `passerelle.dalop.psikalab.space`).

## Formulaire de contact

Le formulaire n'envoie rien : il ouvre la messagerie du visiteur avec un e-mail prérempli vers `contact@psikalab.space`. Pour un envoi direct, il faudra un petit script côté serveur (par exemple le même type de script PHP que sur le site PsikaLab).
