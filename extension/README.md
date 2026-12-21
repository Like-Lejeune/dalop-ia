# Extension navigateur DaLoP IA (Chrome, Edge)

L'extension protège les messages que vous envoyez aux assistants d'IA dans le navigateur
(chatgpt.com, claude.ai, gemini.google.com, copilot.microsoft.com, chat.mistral.ai,
chat.deepseek.com, perplexity.ai, poe.com).

Au moment où vous envoyez un message (touche Entrée ou bouton d'envoi), elle le fait analyser
par la passerelle DaLoP IA installée sur votre poste. Deux modes, choisis côté passerelle par
`DLP_BROWSER_MODE` :

- **Masquage** (par défaut) : l'envoi est retenu quelques dizaines de millisecondes. Si des
  données sensibles sont trouvées, le texte de la zone de saisie est remplacé par sa version
  masquée (`Rappelle le [TELEPHONE_1] pour son virement de [MONTANT_1]`), puis l'envoi repart.
  L'assistant ne reçoit jamais les valeurs. Une notification indique ce qui a été masqué.
- **Observation** : rien n'est modifié ni retardé ; une notification signale les données
  détectées.

Le texte part uniquement vers la passerelle locale (127.0.0.1). Il n'est ni stocké ni journalisé :
la console ne reçoit que des métadonnées (site, types détectés, décision, heure, identifiant
pseudonymisé). Ce que l'outil contrôle et ce qu'il ne garde jamais est affiché aux employés sur
l'**écran de transparence** (http://127.0.0.1:8090/transparence), ouvert à l'installation et
accessible depuis la fenêtre de l'extension (« Ce qui est contrôlé »).

## Installation

1. Lancez le déploiement local :
   `powershell -ExecutionPolicy Bypass -File .\deploy\local\deploy.ps1 -WithAdmin`
   À la fin, notez la ligne **Extension … (jeton : xxxx)**.
2. Ouvrez `chrome://extensions` (ou `edge://extensions`), activez le **Mode développeur**.
3. Cliquez sur **Charger l'extension non empaquetée** et choisissez le dossier `extension`
   du projet.
4. Les réglages s'ouvrent : collez le jeton, indiquez éventuellement votre identifiant, puis
   **Tester la connexion**. Le message de test revient masqué.
5. Épinglez l'icône (bouclier bleu) dans la barre d'outils pour voir le mode et les compteurs.

## Essayer

- **Sans toucher à un vrai service** : ouvrez http://127.0.0.1:8090/dlp-test/, qui imite
  ChatGPT et Claude. Envoyez un exemple : la ligne « Reçu par l'assistant » montre ce que
  l'assistant aurait reçu, avec les jetons à la place des valeurs.
- **En conditions réelles** : utilisez ChatGPT ou Claude normalement, avec des données
  fictives, par exemple « rappelle le +237 699 12 34 56 pour 250 000 FCFA ». Vérifiez dans la
  conversation que l'assistant a bien reçu `[TELEPHONE_1]`.
- Suivez le tout dans la console : http://127.0.0.1:8070 (application « navigateur »,
  fournisseur = le site, décision « masqué »).

## Diagnostic sur un vrai site

1. Sur le site d'IA (claude.ai, chatgpt.com…), envoyez un **faux** exemple :
   « Appelle-moi au 699 12 34 56 ».
2. Cliquez sur l'icône DaLoP IA, puis **Lancer le diagnostic**.
3. Chaque étape s'affiche : zone de saisie trouvée, bouton d'envoi, envoi intercepté, analyse,
   remplacement du texte, relance, envoi confirmé (le site a vidé la zone de saisie).
4. En cas d'échec, **Copier le rapport** et envoyez-le à PsikaLab.

Le rapport ne contient **jamais** le texte saisi : seulement le site, la nature de la zone de
saisie (« éditeur riche (ProseMirror) »), le libellé du bouton d'envoi tel que le site l'affiche
et le résultat de chaque étape.

## Profils des sites

Pour chaque site d'IA, un **profil** donne les sélecteurs CSS de la zone de saisie et du bouton
d'envoi (`engine/dlp_engine/sites_ia.yaml`). L'extension le reçoit de la passerelle
(`GET /dlp/v1/browser/sites`, gardé une heure) et l'essaie en premier ; sinon elle retombe sur
sa détection générique. Quand un site change sa page, PsikaLab publie un **paquet signé** qui
remplace le profil de ce site (`python -m dlp_engine.paquets construire --sites sites.yaml …`) :
les postes se corrigent sans nouvelle version de l'extension.

## En entreprise

L'extension peut être **imposée** par stratégie de groupe ou Intune : installation forcée,
passerelle du réseau interne (HTTPS), jeton et comportement en cas de panne fixés par
l'organisation ; ces champs sont alors grisés dans les réglages. Elle envoie toutes les
5 minutes un **signal de présence** (identifiant de poste tiré au hasard, jamais de contenu ni
de site visité) ; la console signale les postes silencieux. Voir
[deploy/entreprise/README.md](../deploy/entreprise/README.md).

## Comportements à connaître

- **Passerelle injoignable** : par défaut (essai), le message part tel quel et une notification
  prévient qu'il est parti sans protection. En mode fermé (`DLP_BROWSER_FAIL_MODE=closed` ou
  stratégie `failMode`), **l'envoi est bloqué** et le texte reste dans la zone de saisie.
- **Numéros dictés en lettres** (« six neuf neuf, douze, trente-quatre… ») : reconnus en
  français et en anglais, et masqués comme les chiffres.
- **Remplacement refusé par le site** : si le site n'accepte pas le texte masqué, le message
  n'est **pas** envoyé et une notification demande de retirer les données à la main.
- Les réponses de l'assistant contiennent les jetons (`[TELEPHONE_1]`) : contrairement à la
  passerelle API, l'extension ne remet pas les vraies valeurs dans la réponse, car elle ne garde
  pas la table de correspondance.

## Limites

- Les sites d'IA changent souvent leur interface. Les profils intégrés suivent leur structure
  connue et ont été vérifiés sur des pages d'essai qui l'imitent, **pas encore sur les vrais
  sites** : utilisez le diagnostic ci-dessus et signalez les échecs.
- Les fichiers joints ne sont pas encore analysés, seulement le texte du message (et les
  collages, en signalement, si l'option est cochée).
- Passerelle locale uniquement (127.0.0.1 / localhost). Le déploiement en entreprise passera
  par une installation imposée par GPO et une passerelle sur le réseau interne.

## Fichiers

| Fichier | Rôle |
| --- | --- |
| `manifest.json` | Déclaration de l'extension (Manifest V3), sites concernés, permissions |
| `content.js` | Injecté dans les sites d'IA : retient l'envoi, remplace le texte, relance, notifie |
| `background.js` | Service worker : appelle la passerelle, connaît le mode, tient les compteurs |
| `popup.html/js` | Fenêtre de l'icône : mode, état, compteurs du jour, diagnostic de l'onglet, lien vers la transparence |
| `options.html/js` | Réglages : passerelle, jeton, identifiant, notifications |
| `shared.js`, `ui.css`, `icons/` | Réglages partagés, styles, icônes |

Licence : AGPL-3.0-or-later — PsikaLab.
