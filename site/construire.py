#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Génère le site vitrine DaLoP IA (français à la racine, anglais dans en/).

    python site/construire.py

Les pages sont des fichiers HTML statiques, sans dépendance, sans traceur, polices
auto-hébergées : on peut les servir depuis n'importe quel hébergement (nginx, Hostinger…).
Le contenu est dans ce fichier ; modifiez-le puis relancez la commande.
"""
from pathlib import Path

SITE = Path(__file__).resolve().parent
GITHUB = "https://github.com/Like-Lejeune/dalop-ia"
EMAIL = "contact@psikalab.space"

SEARCH = {
 "fr": "Site vitrine bilingue de DaLoP IA, un produit de PsikaLab qui masque les données sensibles avant leur envoi aux assistants d'IA. On y découvre le fonctionnement, la sécurité, les offres et un formulaire pour demander un diagnostic. Charte ivoire, encre et ocre avec une barre de masquage, façon page d'accueil de logiciel B2B.",
 "en": "Bilingual marketing site for DaLoP IA, a PsikaLab product that masks sensitive data before it reaches AI assistants. Visitors learn how it works, its security model and plans, and can request an assessment. Ivory, ink and ochre design built around a redaction bar, like a B2B software landing page.",
}
PAGES = ["index", "produit", "securite", "offres", "a-propos", "contact", "confidentialite"]
EN = {"index": "index", "produit": "product", "securite": "security", "offres": "plans",
      "a-propos": "about", "contact": "contact", "confidentialite": "privacy"}

I = {  # icônes au trait, 24 px
 "lock": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
 "map": '<path d="M12 21s-6.5-5.8-6.5-11.2a6.5 6.5 0 0 1 13 0C18.5 15.2 12 21 12 21z"/><circle cx="12" cy="9.8" r="2.3"/>',
 "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>',
 "chart": '<path d="M4 20V11M10 20V5M16 20v-7M21 20H3"/>',
 "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"/>',
 "type": '<path d="M4 7V5h16v2M9 19h6M12 5v14"/>',
 "puzzle": '<path d="M9 4h6v3a2 2 0 1 0 4 0h1v6h-3a2 2 0 1 0 0 4h3v3H4V4h5z"/>',
 "server": '<rect x="4" y="3.5" width="16" height="7" rx="1.5"/><rect x="4" y="13.5" width="16" height="7" rx="1.5"/><path d="M8 7h.01M8 17h.01"/>',
 "package": '<path d="M12 2.8 3.5 7.5v9L12 21.2l8.5-4.7v-9z"/><path d="M3.5 7.5 12 12l8.5-4.5M12 12v9.2"/>',
 "radar": '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4"/><path d="M12 12 18 6"/>',
 "doc": '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M10 12h5M10 16h5"/>',
 "code": '<path d="m9 8-5 4 5 4M15 8l5 4-5 4"/>',
 "users": '<circle cx="9" cy="8" r="3.2"/><path d="M3.5 19c0-3.2 2.5-5.2 5.5-5.2s5.5 2 5.5 5.2M16 5.2a3 3 0 0 1 0 5.6M17.5 13.9c1.9.6 3 2.4 3 5.1"/>',
 "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m4 7 8 6 8-6"/>',
}
def icon(name):
    return f'<span class="ic" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{I[name]}</svg></span>'

T = {  # textes communs
 "fr": dict(lang="fr", nav=[("produit", "Produit"), ("securite", "Sécurité"), ("offres", "Offres"), ("a-propos", "À propos")],
   cta="Demander un diagnostic", menu="Menu", skip="Aller au contenu", other="EN", other_label="English version",
   tagline="Vos données restent chez vous, même quand vos équipes utilisent l'IA.",
   foot_product="Produit", foot_company="PsikaLab", foot_code="Code ouvert",
   foot_links=[("produit", "Fonctionnement"), ("securite", "Sécurité et transparence"), ("offres", "Offres")],
   foot_company_links=[("a-propos", "À propos"), ("contact", "Contact"), ("confidentialite", "Confidentialité")],
   foot_code_text="Le socle est libre, sous licence AGPL-3.0.", foot_code_link="Voir le code sur GitHub",
   legal="© 2026 PsikaLab · Yaoundé, Cameroun", legal2="Ce site ne dépose aucun cookie et ne contient aucun traceur.",
   logo_alt="DaLoP IA, accueil", a_product="un produit PsikaLab"),
 "en": dict(lang="en", nav=[("produit", "Product"), ("securite", "Security"), ("offres", "Plans"), ("a-propos", "About")],
   cta="Request an assessment", menu="Menu", skip="Skip to content", other="FR", other_label="Version française",
   tagline="Your data stays with you, even when your teams use AI.",
   foot_product="Product", foot_company="PsikaLab", foot_code="Open source",
   foot_links=[("produit", "How it works"), ("securite", "Security and transparency"), ("offres", "Plans")],
   foot_company_links=[("a-propos", "About"), ("contact", "Contact"), ("confidentialite", "Privacy")],
   foot_code_text="The core is free software, licensed AGPL-3.0.", foot_code_link="See the code on GitHub",
   legal="© 2026 PsikaLab · Yaoundé, Cameroon", legal2="This site sets no cookies and contains no trackers.",
   logo_alt="DaLoP IA, home", a_product="a PsikaLab product"),
}

def href(lang, page, here):
    """Lien relatif d'une page « here » (dans la langue lang) vers « page »."""
    name = (EN[page] if lang == "en" else page) + ".html"
    return name

def switch_href(lang, page):
    return f"en/{EN[page]}.html" if lang == "fr" else f"../{page}.html"

def layout(lang, page, title, description, body):
    t = T[lang]
    root = "" if lang == "fr" else "../"
    nav = "".join(
        f'<a href="{href(lang, p, page)}"{" aria-current=\"page\"" if p == page else ""}>{label}</a>' for p, label in t["nav"])
    flinks = "".join(f'<li><a href="{href(lang, p, page)}">{l}</a></li>' for p, l in t["foot_links"])
    clinks = "".join(f'<li><a href="{href(lang, p, page)}">{l}</a></li>' for p, l in t["foot_company_links"])
    alt_lang = "en" if lang == "fr" else "fr"
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="claude:search" content="{SEARCH[lang]}">
<meta name="description" content="{description}">
<meta name="theme-color" content="#14161A">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:image" content="{root}assets/img/signe-128.png">
<link rel="alternate" hreflang="{alt_lang}" href="{switch_href(lang, page)}">
<link rel="icon" href="{root}assets/img/favicon.ico" sizes="any">
<link rel="icon" href="{root}assets/img/signe.svg" type="image/svg+xml">
<link rel="preload" href="{root}assets/fonts/SpaceGrotesk-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{root}assets/fonts/Inter-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}assets/site.css">
</head>
<body>
<a class="skip" href="#contenu">{t["skip"]}</a>
<header class="top">
 <div class="wrap">
  <a class="brand" href="{href(lang, "index", page)}"><img src="{root}assets/img/logo-sombre.svg" alt="{t["logo_alt"]}" width="170" height="34"></a>
  <button class="menu" type="button" aria-expanded="false" aria-controls="nav">{t["menu"]}</button>
  <nav class="nav" id="nav" aria-label="Navigation">
   {nav}
   <a class="lang" href="{switch_href(lang, page)}" hreflang="{alt_lang}" lang="{alt_lang}" aria-label="{t["other_label"]}">{t["other"]}</a>
   <a class="btn btn--main" href="{href(lang, "contact", page)}">{t["cta"]}</a>
  </nav>
 </div>
</header>
<main id="contenu">
{body}
</main>
<footer class="foot">
 <div class="wrap">
  <div style="display:flex;flex-direction:column;gap:14px">
   <img src="{root}assets/img/logo-sombre.svg" alt="DaLoP IA" width="160" height="32">
   <p>{t["tagline"]}</p>
   <p>{t["a_product"]}</p>
  </div>
  <div><h3>{t["foot_product"]}</h3><ul>{flinks}</ul></div>
  <div><h3>{t["foot_company"]}</h3><ul>{clinks}<li><a href="mailto:{EMAIL}">{EMAIL}</a></li></ul></div>
  <div><h3>{t["foot_code"]}</h3><p>{t["foot_code_text"]}</p><p style="margin-top:8px"><a href="{GITHUB}">{t["foot_code_link"]}</a></p></div>
  <div class="legal"><span>{t["legal"]}</span><span>{t["legal2"]}</span></div>
 </div>
</footer>
<script src="{root}assets/site.js" defer></script>
</body>
</html>
"""

def tok(t):
    return f'<span class="tok">{t}</span>'

def demo(lang, root):
    if lang == "fr":
        typed = ('Relance Mme Ngono au <span class="v">+237 699 12 34 56</span> pour le virement de '
                 '<span class="v">2 500 000 FCFA</span>, RIB <span class="v">10005 00001 01234567891 88</span>.')
        masked = f'Relance Mme Ngono au {tok("[TELEPHONE_1]")} pour le virement de {tok("[MONTANT_1]")}, RIB {tok("[RIB_1]")}.'
        lab1, lab2 = "Tapé par l'employé", "Reçu par l'assistant d'IA"
        toast = "<b>Données masquées avant l'envoi</b>Téléphone · Montant · RIB. L'assistant reçoit des jetons à la place des valeurs."
        site, b1, b2 = "chatgpt.com · protégé par DaLoP IA", "Voir ce que reçoit l'IA", "Revoir le message original"
        aria = "Démonstration : un message avant et après masquage"
    else:
        typed = ('Follow up with Mrs Ngono on <span class="v">+237 699 12 34 56</span> about the '
                 '<span class="v">2,500,000 FCFA</span> transfer, account <span class="v">10005 00001 01234567891 88</span>.')
        masked = f'Follow up with Mrs Ngono on {tok("[TELEPHONE_1]")} about the {tok("[MONTANT_1]")} transfer, account {tok("[RIB_1]")}.'
        lab1, lab2 = "Typed by the employee", "Received by the AI assistant"
        toast = "<b>Data masked before sending</b>Phone · Amount · Bank account. The assistant gets tokens instead of the values."
        site, b1, b2 = "chatgpt.com · protected by DaLoP IA", "See what the AI receives", "Show the original message"
        aria = "Demo: a message before and after masking"
    return f"""<div class="demo" data-state="original" data-show-masked="{b1}" data-show-original="{b2}" role="group" aria-label="{aria}">
 <div class="bar"><img src="{root}assets/img/signe-sombre.svg" alt="" width="22" height="22">{site}</div>
 <div class="before"><div class="lbl">{lab1}</div></div>
 <div class="after"><div class="lbl">{lab2}</div></div>
 <div class="msg" aria-live="polite"><span class="before">{typed}</span><span class="after">{masked}</span></div>
 <div class="toast after"><img src="{root}assets/img/signe.svg" alt="" width="24" height="24"><div>{toast}</div></div>
 <div class="ctrl"><span class="lbl">DaLoP IA</span><button type="button">{b1}</button></div>
</div>"""

# ------------------------------------------------------------------ contenu des pages
import json as _json

HOME = {
 "fr": dict(
  title="DaLoP IA — vos équipes utilisent l'IA, vos données restent chez vous",
  description="DaLoP IA masque les données sensibles avant qu'elles partent vers ChatGPT, Claude ou Gemini. Sur vos serveurs, conçu pour la zone CEMAC. Essayez la démo dans votre navigateur.",
  pill="Protection des données · IA · zone CEMAC",
  h1a="Vos équipes utilisent l'IA.", h1b="Vos données restent ici.",
  lead="DaLoP IA intercepte chaque message envoyé à ChatGPT, Claude ou Gemini, repère les données sensibles et les remplace par des jetons avant l'envoi. L'IA comprend la demande. Elle ne voit jamais le RIB.",
  cta1="Demander un diagnostic", cta2="Essayer en direct",
  ticks=["Rien à changer pour les employés", "Analyse sur vos serveurs", "Formats CEMAC natifs", "Code ouvert"],
  site="Assistant d'IA", guard="Protégé par DaLoP IA", who="Reçu par l'IA",
  tabs=["Relance client", "Clé d'API", "Numéro en lettres"],
  scenes=[
   dict(segs=[["Rédige une relance pour Mme Ngono au "],["+237 699 12 34 56","[TELEPHONE_1]"],[" pour le virement de "],["2 500 000 FCFA","[MONTANT_1]"],[", RIB "],["10005 00001 01234567891 88","[RIB_1]"],["."]],
        toast="<b>3 données masquées avant l'envoi</b>Téléphone · Montant · RIB"),
   dict(segs=[["Pourquoi mon script plante ? J'utilise la clé "],["sk-live-4f9KdQ2pX7mZt8Rw","[SECRET_1]"],[" et j'écris à "],["dsi@banque-exemple.cm","[EMAIL_1]"],["."]],
        toast="<b>2 données masquées avant l'envoi</b>Clé d'API · E-mail"),
   dict(segs=[["Le client demande qu'on le rappelle au "],["six neuf neuf, douze, trente-quatre, cinquante-six","[TELEPHONE_1]"],[" demain matin."]],
        toast="<b>Numéro écrit en lettres, masqué quand même</b>Téléphone"),
  ],
  tokbar="[RIB_1]|[TELEPHONE_1]|[MONTANT_1]|[NIU_1]|[CARTE_1]|[SECRET_1]|[EMAIL_1]|[TELEPHONE_2]",
  marks=[("Prototype", "fonctionnel, testé sous Windows et Linux"), ("8", "assistants d'IA couverts dans le navigateur"), ("AGPL", "code ouvert et vérifiable"), ("CM", "conçu et développé à Yaoundé")],
  pb_k="Le constat", pb_t="Le copier-coller le plus dangereux de l'entreprise.",
  pb_l="Personne ne veut faire fuiter de données. Chacun veut juste aller plus vite.",
  stories=[
   ("Chargée de clientèle", "Elle colle un relevé pour rédiger une relance.", 'Relance Mme Ngono, RIB <span class="v">10005 00001 0123…</span>'),
   ("Développeur", "Il colle son code pour trouver un bug, clé d'API comprise.", 'API_KEY = "<span class="v">sk-live-4f9K…</span>"'),
   ("Comptable", "Il écrit le numéro en lettres en pensant contourner les filtres.", 'au <span class="v">six neuf neuf, douze…</span>'),
  ],
  turn_t="Une fois envoyé, impossible de rappeler le message.", turn_p="Il est sur les serveurs du fournisseur d'IA, hors de l'entreprise et souvent hors du pays. Et sans outil, la direction ne le sait même pas.",
  how_k="Comment ça marche", how_t="Trois maillons. Tout le contrôle reste chez vous.",
  how_l="Aucune donnée ne passe par PsikaLab : la détection tourne sur votre propre serveur.",
  st1=("L'employé envoie", "Dans ChatGPT, Claude, Gemini ou Copilot, comme d'habitude.", "+237 699 12 34 56"),
  home_lbl="Votre réseau",
  st2=("L'extension intercepte", "Au clic ou à la touche Entrée, avant tout envoi.", ""),
  st3=("La passerelle masque", "Règles vérifiées, nombres en lettres, IA locale.", "[TELEPHONE_1]"),
  st4=("L'IA reçoit des jetons", "Elle répond normalement. L'employé est prévenu.", "[TELEPHONE_1]"),
  try_k="Essayez", try_t="Collez un texte. Regardez ce que l'IA recevrait.",
  try_l="Cette démonstration tourne entièrement dans votre navigateur : rien n'est envoyé. C'est une version simplifiée ; le vrai moteur, sur vos serveurs, applique davantage de règles.",
  try_in="Ce que tape l'employé", try_out="Ce que reçoit l'assistant d'IA", try_found="Détecté",
  samples=[("Relance client", "Bonjour, peux-tu relancer M. Abena au 677 45 12 90 ? Il doit 1 250 000 FCFA, RIB 10005 00001 01234567891 88."),
           ("Développeur", "Mon appel échoue avec la clé sk-test-9QwErTy12345678Abcd, contact : it@entreprise-exemple.cm"),
           ("En toutes lettres", "Rappelle la cliente au six cinq zéro, quarante-cinq, douze, quatre-vingt-dix demain."),
           ("Carte bancaire", "Le client a payé avec la carte 4111 1111 1111 1111, peux-tu vérifier ?")],
  try_default="Bonjour, peux-tu relancer M. Abena au 677 45 12 90 ? Il doit 1 250 000 FCFA, RIB 10005 00001 01234567891 88.",
  try_labels={"empty": "Le texte masqué apparaît ici.", "none": "Aucune donnée sensible détectée", "SECRET": "Secret", "EMAIL": "E-mail", "RIB": "RIB", "CARTE": "Carte", "MONTANT": "Montant", "TELEPHONE": "Téléphone"},
  det_k="Détection", det_t="Pensé pour les données de la région.",
  det_l="Les outils conçus ailleurs ignorent les formats locaux. DaLoP IA vérifie ce qu'il détecte pour éviter les fausses alertes.",
  det=[("RIB CEMAC, clé de contrôle calculée", "[RIB_1]"), ("MTN et Orange, même écrits en lettres", "[TELEPHONE_1]"), ("Montants en FCFA", "[MONTANT_1]"), ("NIU et CNI", "[NIU_1]"), ("Cartes bancaires, contrôle de Luhn", "[CARTE_1]"), ("Clés d'API, mots de passe, e-mails", "[SECRET_1]"), ("Noms et adresses, IA locale (en test)", "[NOM_1]")],
  con_k="Pour la direction", con_t="Voir les risques. Jamais le contenu.",
  con_l="La console montre ce qui part, vers quels outils, et quels postes ne sont plus protégés. Elle ne contient ni texte ni valeur.",
  con_tag="Données de démonstration",
  kpis=[("1 284", "requêtes analysées"), ("212", "contenaient des données sensibles"), ("9", "outils d'IA repérés"), ("2", "postes silencieux")],
  con_types="Types de données masquées", con_shadow="Shadow IA : outils repérés sur le réseau",
  bars=[("Téléphone", 78), ("Montant", 54), ("RIB", 31), ("E-mail", 27), ("Secret", 12)],
  shadow=[("ChatGPT", "couvert"), ("Claude", "couvert"), ("Gemini", "couvert"), ("DeepL", "non couvert"), ("Application de bureau", "non couvert")],
  cov="couvert",
  aud_k="Pour qui", aud_t="Pour celles et ceux qui manipulent des données sensibles.",
  aud=[("Banques et microfinances", "Relevés, RIB, mobile money, dossiers de crédit.", "[RIB_1]", ""), ("Assurances", "Contrats, sinistres, identités des assurés.", "[NIU_1]", ""), ("Administrations", "Identifiants, dossiers d'usagers, échanges internes.", "[EMAIL_1]", ""), ("Santé", "Identifiants patients, vocabulaire médical.", "[NOM_1]", "bientôt")],
  cmp_k="Comparer", cmp_t="Interdire, importer, ou maîtriser.",
  cmp_cols=["", "Interdire l'IA", "Suites internationales", "DaLoP IA"],
  cmp_rows=[("Les équipes gardent l'IA", "Non, ou en cachette", "Oui", "Oui"),
            ("Formats CEMAC (RIB, MTN, Orange, FCFA)", "—", "Génériques", "Natifs et vérifiés"),
            ("Où se fait l'analyse", "—", "Souvent dans le cloud de l'éditeur", "Sur vos serveurs"),
            ("Licences prérequises", "—", "Souvent une suite premium", "Aucune"),
            ("Code vérifiable par vos auditeurs", "—", "Rarement", "Oui, licence AGPL"),
            ("Support", "—", "Souvent en anglais, à distance", "En français et en anglais, sur place")],
  off_k="Offres", off_t="Commencez par mesurer.",
  offers=[("Communauté", "Gratuit", "Le socle libre, installé par vos équipes."), ("Diagnostic Shadow IA", "Forfait", "Quelques semaines en observation, puis un rapport clair."), ("Entreprise", "Par poste et par an", "Masquage, règles à jour, console, support."), ("Services", "Sur devis", "Installation, intégration, sensibilisation.")],
  off_more="Détail des offres",
  road_k="Où nous en sommes", road_t="Un prototype qui fonctionne. Des pilotes à lancer.",
  done=["Masquage dans le navigateur et par API", "Console et découverte du Shadow IA", "Déploiement serveur, HTTPS, sauvegardes", "Mises à jour signées", "Tests automatiques Windows et Linux"],
  next=["Pilotes en conditions réelles", "Analyse des fichiers joints", "IA locale mesurée sur données anonymisées", "Module santé"],
  done_t="Déjà fait", next_t="Prochaines étapes",
  fin_t="Mesurez ce que vos équipes envoient vraiment à l'IA.", fin_p="Le diagnostic Shadow IA installe DaLoP IA en observation et vous remet un rapport, sans rien bloquer. Nous cherchons aussi des organisations pilotes.",
 ),
 "en": dict(
  title="DaLoP IA — your teams use AI, your data stays with you",
  description="DaLoP IA masks sensitive data before it reaches ChatGPT, Claude or Gemini. On your own servers, built for Central Africa. Try the demo in your browser.",
  pill="Data protection · AI · Central Africa",
  h1a="Your teams use AI.", h1b="Your data stays here.",
  lead="DaLoP IA intercepts every message sent to ChatGPT, Claude or Gemini, spots sensitive data and replaces it with tokens before it leaves. The AI understands the request. It never sees the bank account.",
  cta1="Request an assessment", cta2="Try it live",
  ticks=["Nothing changes for employees", "Analysis on your servers", "Native CEMAC formats", "Open source"],
  site="AI assistant", guard="Protected by DaLoP IA", who="Received by the AI",
  tabs=["Client follow-up", "API key", "Number in words"],
  scenes=[
   dict(segs=[["Write a follow-up to Mrs Ngono on "],["+237 699 12 34 56","[TELEPHONE_1]"],[" about the "],["2,500,000 FCFA","[MONTANT_1]"],[" transfer, account "],["10005 00001 01234567891 88","[RIB_1]"],["."]],
        toast="<b>3 items masked before sending</b>Phone · Amount · Bank account"),
   dict(segs=[["Why does my script crash? I use the key "],["sk-live-4f9KdQ2pX7mZt8Rw","[SECRET_1]"],[" and email "],["it@bank-example.cm","[EMAIL_1]"],["."]],
        toast="<b>2 items masked before sending</b>API key · Email"),
   dict(segs=[["The client wants a call back on "],["six nine nine, twelve, thirty-four, fifty-six","[TELEPHONE_1]"],[" tomorrow morning."]],
        toast="<b>Number spelled out, masked anyway</b>Phone"),
  ],
  tokbar="[RIB_1]|[TELEPHONE_1]|[MONTANT_1]|[NIU_1]|[CARTE_1]|[SECRET_1]|[EMAIL_1]|[TELEPHONE_2]",
  marks=[("Prototype", "working, tested on Windows and Linux"), ("8", "AI assistants covered in the browser"), ("AGPL", "open, auditable code"), ("CM", "designed and built in Yaoundé")],
  pb_k="The problem", pb_t="The most dangerous copy-paste in the company.",
  pb_l="Nobody wants to leak data. Everyone just wants to go faster.",
  stories=[
   ("Customer advisor", "She pastes a statement to draft a reminder.", 'Remind Mrs Ngono, account <span class="v">10005 00001 0123…</span>'),
   ("Developer", "He pastes his code to find a bug, API key included.", 'API_KEY = "<span class="v">sk-live-4f9K…</span>"'),
   ("Accountant", "He spells the number out, thinking it slips past filters.", 'on <span class="v">six nine nine, twelve…</span>'),
  ],
  turn_t="Once sent, there's no taking it back.", turn_p="It sits on the AI provider's servers, outside the company and often outside the country. And without a tool, management doesn't even know.",
  how_k="How it works", how_t="Three links. All the control stays with you.",
  how_l="No data goes through PsikaLab: detection runs on your own server.",
  st1=("The employee sends", "In ChatGPT, Claude, Gemini or Copilot, as usual.", "+237 699 12 34 56"),
  home_lbl="Your network",
  st2=("The extension steps in", "On click or Enter, before anything leaves.", ""),
  st3=("The gateway masks", "Verified rules, numbers in words, local AI.", "[TELEPHONE_1]"),
  st4=("The AI gets tokens", "It answers normally. The employee is told.", "[TELEPHONE_1]"),
  try_k="Try it", try_t="Paste some text. See what the AI would receive.",
  try_l="This demo runs entirely in your browser: nothing is sent. It is a simplified version; the real engine, on your servers, applies more rules.",
  try_in="What the employee types", try_out="What the AI assistant receives", try_found="Detected",
  samples=[("Client follow-up", "Hi, can you remind Mr Abena on 677 45 12 90? He owes 1,250,000 FCFA, account 10005 00001 01234567891 88."),
           ("Developer", "My call fails with key sk-test-9QwErTy12345678Abcd, contact: it@company-example.cm"),
           ("Spelled out", "Call the client back on six five zero, forty-five, twelve, ninety tomorrow."),
           ("Payment card", "The client paid with card 4111 1111 1111 1111, can you check?")],
  try_default="Hi, can you remind Mr Abena on 677 45 12 90? He owes 1,250,000 FCFA, account 10005 00001 01234567891 88.",
  try_labels={"empty": "The masked text appears here.", "none": "No sensitive data detected", "SECRET": "Secret", "EMAIL": "Email", "RIB": "Bank account", "CARTE": "Card", "MONTANT": "Amount", "TELEPHONE": "Phone"},
  det_k="Detection", det_t="Designed for the region's data.",
  det_l="Tools built elsewhere ignore local formats. DaLoP IA verifies what it finds to avoid false alarms.",
  det=[("CEMAC bank accounts, check key computed", "[RIB_1]"), ("MTN and Orange, even spelled out", "[TELEPHONE_1]"), ("Amounts in FCFA", "[MONTANT_1]"), ("Taxpayer number, national ID", "[NIU_1]"), ("Payment cards, Luhn check", "[CARTE_1]"), ("API keys, passwords, emails", "[SECRET_1]"), ("Names and addresses, local AI (in testing)", "[NOM_1]")],
  con_k="For management", con_t="See the risks. Never the content.",
  con_l="The console shows what leaves, to which tools, and which devices are no longer protected. It holds no text and no values.",
  con_tag="Demo data",
  kpis=[("1,284", "requests analysed"), ("212", "contained sensitive data"), ("9", "AI tools spotted"), ("2", "silent devices")],
  con_types="Types of data masked", con_shadow="Shadow AI: tools seen on the network",
  bars=[("Phone", 78), ("Amount", 54), ("Bank account", 31), ("Email", 27), ("Secret", 12)],
  shadow=[("ChatGPT", "covered"), ("Claude", "covered"), ("Gemini", "covered"), ("DeepL", "not covered"), ("Desktop app", "not covered")],
  cov="covered",
  aud_k="Who it's for", aud_t="For the people who handle sensitive data.",
  aud=[("Banks and microfinance", "Statements, accounts, mobile money, loan files.", "[RIB_1]", ""), ("Insurance", "Policies, claims, policyholder identities.", "[NIU_1]", ""), ("Public sector", "Identifiers, citizen files, internal exchanges.", "[EMAIL_1]", ""), ("Healthcare", "Patient identifiers, medical vocabulary.", "[NOM_1]", "soon")],
  cmp_k="Compare", cmp_t="Ban it, import it, or master it.",
  cmp_cols=["", "Banning AI", "International suites", "DaLoP IA"],
  cmp_rows=[("Teams keep using AI", "No, or in secret", "Yes", "Yes"),
            ("CEMAC formats (accounts, MTN, Orange, FCFA)", "—", "Generic", "Native and verified"),
            ("Where analysis runs", "—", "Often in the vendor's cloud", "On your servers"),
            ("Licences required", "—", "Often a premium suite", "None"),
            ("Code your auditors can check", "—", "Rarely", "Yes, AGPL licence"),
            ("Support", "—", "Often remote, in English", "French and English, on site")],
  off_k="Plans", off_t="Start by measuring.",
  offers=[("Community", "Free", "The open-source core, run by your team."), ("Shadow AI assessment", "Fixed fee", "A few weeks in observation, then a clear report."), ("Enterprise", "Per device, per year", "Masking, updated rules, console, support."), ("Services", "On quote", "Installation, integration, staff awareness.")],
  off_more="See plans in detail",
  road_k="Where we are", road_t="A working prototype. Pilots to launch.",
  done=["Masking in the browser and via API", "Console and Shadow AI discovery", "Server deployment, HTTPS, backups", "Signed updates", "Automated tests on Windows and Linux"],
  next=["Real-world pilots", "Scanning file attachments", "Local AI measured on anonymised data", "Health module"],
  done_t="Done", next_t="Next",
  fin_t="Find out what your teams really send to AI.", fin_p="The Shadow AI assessment runs DaLoP IA in observation mode and hands you a report, without blocking anything. We're also looking for pilot organisations.",
 ),
}

def home(lang):
    root = "" if lang == "fr" else "../"
    h = HOME[lang]
    L = lambda p: href(lang, p, "index")
    scenes = _json.dumps(h["scenes"], ensure_ascii=False).replace("</", "<\\/")
    tabs = "".join(f'<button type="button" aria-pressed="{"true" if i == 0 else "false"}">{t}</button>' for i, t in enumerate(h["tabs"]))
    ticks = "".join(f"<li>{t}</li>" for t in h["ticks"])
    marks = "".join(f"<span><b>{a}</b>{b}</span>" for a, b in h["marks"])
    stories = "".join(f'<article><span class="who">{w}</span><h3>{t}</h3><div class="snip">{s}</div></article>' for w, t, s in h["stories"])
    def stage(st, cls=""):
        tag = f'<span class="tag{cls}">{st[2]}</span>' if st[2] else ""
        return f'<div class="stage"><h3>{st[0]}</h3><p>{st[1]}</p>{tag}</div>'
    samples = "".join(f'<button type="button" data-text="{t}">{n}</button>' for n, t in h["samples"])
    det = "".join(f"<div><span>{a}</span>{tok(b)}</div>" for a, b in h["det"])
    kpis = "".join(f'<div class="kpi"><b>{a}</b><span>{b}</span></div>' for a, b in h["kpis"])
    mx = max(v for _, v in h["bars"])
    bars = "".join(f'<div class="hbar"><span>{n}</span><i style="width:{round(v / mx * 100)}%"></i><em>{v}</em></div>' for n, v in h["bars"])
    shadow = "".join(f'<li><span>{n}</span><span class="st {"ok" if s == h["cov"] else "no"}">{s}</span></li>' for n, s in h["shadow"])
    aud = "".join(f'<article><span class="tok">{t}</span><h3>{n}</h3><p>{d}</p>{f"<span class=soon>{soon}</span>" if soon else ""}</article>' for n, d, t, soon in h["aud"])
    head_row = "".join(f'<th scope="col"{" class=us" if i == 3 else ""}>{c}</th>' for i, c in enumerate(h["cmp_cols"]))
    rows = "".join(f'<tr><th scope="row">{r[0]}</th><td>{r[1]}</td><td>{r[2]}</td><td class="us">{r[3]}</td></tr>' for r in h["cmp_rows"])
    offers = "".join(f'<div class="card offer{" offer--main" if i == 1 else ""}"><h3>{n}</h3><p class="price">{p}</p><p>{d}</p></div>' for i, (n, p, d) in enumerate(h["offers"]))
    done = "".join(f"<li>{x}</li>" for x in h["done"])
    nxt = "".join(f"<li>{x}</li>" for x in h["next"])
    labels = _json.dumps(h["try_labels"], ensure_ascii=False)
    body = f"""
<section class="h-hero"><div class="wrap">
 <div>
  <span class="pill">{h['pill']}</span>
  <h1>{h['h1a']}<span class="l2">{h['h1b']}</span></h1>
  <p class="lead">{h['lead']}</p>
  <div class="actions"><a class="btn btn--main" href="{L('contact')}">{h['cta1']}</a><a class="btn btn--ghost" style="border-color:#5A5650;color:var(--on-ink)" href="#essayer">{h['cta2']}</a></div>
  <ul class="ticks">{ticks}</ul>
 </div>
 <div>
  <div class="scene" aria-live="polite">
   <div class="chat">
    <div class="chat-top"><i></i><i></i><i></i><span>{h['site']}</span><b><img src="{root}assets/img/signe.svg" alt="" width="18" height="18">{h['guard']}</b></div>
    <div class="body"><div class="bubble"><span class="who">{h['who']}</span><span class="txt"></span></div><div class="reply" aria-hidden="true"><i></i><i></i><i></i></div></div>
    <div class="composer"><span class="txt"></span><span class="scan" aria-hidden="true"></span><span class="send" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M6 11l6-6 6 6"/></svg></span></div>
   </div>
   <div class="badge-out"><img src="{root}assets/img/signe.svg" alt="" width="26" height="26"><div class="txt"></div></div>
  </div>
  <div class="scene-tabs" role="group">{tabs}</div>
  <script type="application/json" id="scenes">{scenes}</script>
 </div>
</div></section>
<div class="tokbar" aria-hidden="true"><div class="track" data-words="{h['tokbar']}"></div></div>
<section class="marks"><div class="wrap">{marks}</div></section>

<section class="section big"><div class="wrap">
 <span class="kicker">{h['pb_k']}</span><h2 style="margin-top:14px">{h['pb_t']}</h2><p class="lead" style="margin-top:16px">{h['pb_l']}</p>
 <div class="story">{stories}</div>
 <div class="turn"><img src="{root}assets/img/signe-sombre.svg" alt="" width="96" height="96"><div><strong>{h['turn_t']}</strong><p>{h['turn_p']}</p></div></div>
</div></section>

<section class="section section--ink big" id="comment"><div class="wrap">
 <span class="kicker">{h['how_k']}</span><h2 style="margin-top:14px">{h['how_t']}</h2><p class="lead" style="margin-top:16px">{h['how_l']}</p>
 <div class="pipe">
  {stage(h['st1'])}<span class="wire" aria-hidden="true"></span>
  <div class="home"><em>{h['home_lbl']}</em>{stage(h['st2'])}<span class="wire" aria-hidden="true"></span>{stage(h['st3'], ' ok')}</div>
  <span class="wire" aria-hidden="true"></span>{stage(h['st4'], ' ok')}
 </div>
</div></section>

<section class="section section--sand big" id="essayer"><div class="wrap">
 <span class="kicker">{h['try_k']}</span><h2 style="margin-top:14px">{h['try_t']}</h2><p class="lead" style="margin-top:16px">{h['try_l']}</p>
 <div class="try">
  <div class="pane"><label class="lbl" for="try-in">{h['try_in']}</label><textarea id="try-in" spellcheck="false">{h['try_default']}</textarea><div class="samples">{samples}</div></div>
  <div class="pane dark"><span class="lbl">{h['try_out']}</span><div class="out" id="try-out" aria-live="polite"></div><span class="lbl">{h['try_found']}</span><div class="found" id="try-found"></div></div>
 </div>
 <script type="application/json" id="try-labels">{labels}</script>
</div></section>

<section class="section section--ink big"><div class="wrap split">
 <div class="head" style="margin:0"><span class="kicker">{h['det_k']}</span><h2>{h['det_t']}</h2><p class="lead">{h['det_l']}</p></div>
 <div class="rows">{det}</div>
</div></section>

<section class="section big"><div class="wrap">
 <span class="kicker">{h['con_k']}</span><h2 style="margin-top:14px">{h['con_t']}</h2><p class="lead" style="margin-top:16px">{h['con_l']}</p>
 <div class="console" style="margin-top:44px">
  <div class="bar"><img src="{root}assets/img/logo-sombre.svg" alt="DaLoP IA" width="100" height="20"><span>Console</span><span class="demo-tag">{h['con_tag']}</span></div>
  <div class="grid4">{kpis}</div>
  <div class="cols"><div><h4>{h['con_types']}</h4>{bars}</div><div><h4>{h['con_shadow']}</h4><ul class="shadow-list">{shadow}</ul></div></div>
 </div>
</div></section>

<section class="section section--ink big"><div class="wrap">
 <span class="kicker">{h['aud_k']}</span><h2 style="margin-top:14px">{h['aud_t']}</h2>
 <div class="aud">{aud}</div>
</div></section>

<section class="section big"><div class="wrap">
 <span class="kicker">{h['cmp_k']}</span><h2 style="margin-top:14px">{h['cmp_t']}</h2>
 <div class="cmp-wrap"><table class="cmp"><thead><tr>{head_row}</tr></thead><tbody>{rows}</tbody></table></div>
</div></section>

<section class="section section--sand big"><div class="wrap">
 <span class="kicker">{h['off_k']}</span><h2 style="margin-top:14px">{h['off_t']}</h2>
 <div class="grid g4" style="margin-top:40px">{offers}</div>
 <p style="margin-top:24px"><a href="{L('offres')}">{h['off_more']} →</a></p>
</div></section>

<section class="section big"><div class="wrap split">
 <div class="head" style="margin:0"><span class="kicker">{h['road_k']}</span><h2>{h['road_t']}</h2></div>
 <div class="grid g2"><div><h3 style="margin-bottom:16px">{h['done_t']}</h3><ul class="checks">{done}</ul></div><div><h3 style="margin-bottom:16px">{h['next_t']}</h3><ul class="checks next">{nxt}</ul></div></div>
</div></section>

<section class="section final"><div class="wrap">
 <div><h2>{h['fin_t']}</h2><p>{h['fin_p']}</p></div>
 <a class="btn" href="{L('contact')}">{h['cta1']}</a>
</div></section>
"""
    return dict(title=h["title"], description=h["description"], body=body)

def head(kicker, title, lead):
    return f'<section class="page-head"><div class="wrap"><span class="kicker">{kicker}</span><h1>{title}</h1><p class="lead">{lead}</p></div></section>'

def product(lang):
    L = lambda p: href(lang, p, "produit")
    if lang == "fr":
        return dict(title="Produit — DaLoP IA", description="Extension navigateur, passerelle locale et console : comment DaLoP IA protège les données envoyées aux assistants d'IA.",
          body=head("Produit", "Une extension, une passerelle, une console.", "Trois pièces qui s'installent chez vous et travaillent ensemble. Rien ne dépend d'un service extérieur.") + f"""
<section class="section section--sand"><div class="wrap grid g3">
 <div class="card">{icon('puzzle')}<h3>Extension navigateur</h3><p>Pour Chrome et Edge. Elle intercepte l'envoi sur ChatGPT, Claude, Gemini, Copilot, Mistral, DeepSeek, Perplexity et Poe, par la touche Entrée comme par le bouton, dans une zone de texte ou un éditeur riche.</p></div>
 <div class="card">{icon('server')}<h3>Passerelle</h3><p>Le cœur du produit, sur vos serveurs (Linux, Windows Server ou Docker). Elle analyse le texte, remplace les valeurs par des jetons et ne garde que des métadonnées.</p></div>
 <div class="card">{icon('chart')}<h3>Console</h3><p>Pour la DSI et la conformité : volume de requêtes à risque, types de données, utilisateurs pseudonymisés, outils d'IA repérés, postes silencieux.</p></div>
</div></section>
<section class="section"><div class="wrap split">
 <div class="prose"><h2>La détection en trois couches</h2>
  <p>1. <b>Règles vérifiées</b> : chaque motif est contrôlé (clé du RIB, algorithme de Luhn, formats d'opérateurs) pour éviter les fausses alertes.</p>
  <p>2. <b>Nombres écrits en lettres</b> : « six neuf neuf, douze, trente-quatre… » est relu comme un numéro, en français et en anglais.</p>
  <p>3. <b>IA locale</b> : un modèle compact pour les noms et les adresses, qui tourne chez vous. <span class="badge">en test</span></p>
  <p>Les règles sont organisées en <b>packs</b> par domaine (identité, finance, mobile money, secrets) et activées par profil : une microfinance et une clinique n'ont pas les mêmes besoins.</p></div>
 <div class="prose"><h2>Deux modes, un comportement prévisible</h2>
  <p><b>Observation</b> : DaLoP IA mesure sans rien modifier. Idéal pour commencer et pour le diagnostic.</p>
  <p><b>Masquage</b> : les valeurs sensibles sont remplacées avant l'envoi, l'employé est prévenu par une notification.</p>
  <p><b>Si la passerelle ne répond pas</b>, vous choisissez : laisser passer avec un avertissement, ou bloquer l'envoi.</p>
  <p><b>Pour vos propres applications</b>, la passerelle se place devant les API d'OpenAI et d'Anthropic et masque de la même façon.</p></div>
</div></section>
<section class="section section--ink"><div class="wrap">
 <div class="head"><span class="kicker">Shadow IA</span><h2>Savoir quels outils d'IA sont utilisés.</h2><p class="lead">La console lit les journaux de votre proxy ou de votre DNS et repère une trentaine de services d'IA, y compris ceux que l'extension ne couvre pas encore. Les postes sont pseudonymisés.</p></div>
</div></section>
<section class="section"><div class="wrap grid g3">
 <div class="card">{icon('settings')}<h3>Déploiement en entreprise</h3><p>Extension imposée par stratégie de groupe ou Intune, réglages verrouillés, passerelle en HTTPS sur le réseau interne, signal de présence des postes.</p></div>
 <div class="card">{icon('package')}<h3>Mises à jour signées</h3><p>Règles, profils des sites d'IA et modèle arrivent en paquets signés. Votre serveur vérifie la signature avant d'installer, et peut revenir en arrière.</p></div>
 <div class="card">{icon('code')}<h3>Code ouvert</h3><p>Le socle est publié sous licence AGPL-3.0 : vos équipes et vos auditeurs peuvent vérifier ce qu'il fait. <a href="{GITHUB}">Voir sur GitHub</a></p></div>
</div></section>
<section class="section section--sand"><div class="wrap prose">
 <h2>Ce qui n'est pas encore couvert</h2>
 <p>Nous préférons le dire clairement :</p>
 <ul><li>les fichiers joints (PDF, Excel) ne sont pas encore analysés ;</li><li>les applications d'IA de bureau et mobiles ne passent pas par l'extension : la console les repère, sans les masquer ;</li><li>l'IA locale pour les noms et adresses est en test ;</li><li>les sites d'IA changent souvent : leurs profils sont mis à jour par paquets signés.</li></ul>
 <p><a class="btn btn--main" href="{L('contact')}">Demander un diagnostic</a></p>
</div></section>""")
    return dict(title="Product — DaLoP IA", description="Browser extension, local gateway and console: how DaLoP IA protects data sent to AI assistants.",
      body=head("Product", "An extension, a gateway, a console.", "Three parts that run on your premises and work together. Nothing depends on an outside service.") + f"""
<section class="section section--sand"><div class="wrap grid g3">
 <div class="card">{icon('puzzle')}<h3>Browser extension</h3><p>For Chrome and Edge. It steps in when sending on ChatGPT, Claude, Gemini, Copilot, Mistral, DeepSeek, Perplexity and Poe, with the Enter key or the button, in a plain text box or a rich editor.</p></div>
 <div class="card">{icon('server')}<h3>Gateway</h3><p>The heart of the product, on your servers (Linux, Windows Server or Docker). It analyses the text, replaces values with tokens and keeps metadata only.</p></div>
 <div class="card">{icon('chart')}<h3>Console</h3><p>For IT and compliance: volume of risky requests, data types, pseudonymised users, AI tools spotted, silent devices.</p></div>
</div></section>
<section class="section"><div class="wrap split">
 <div class="prose"><h2>Three layers of detection</h2>
  <p>1. <b>Verified rules</b>: each pattern is checked (RIB check key, Luhn algorithm, operator formats) to avoid false alarms.</p>
  <p>2. <b>Numbers in words</b>: “six nine nine, twelve, thirty-four…” is read back as a number, in French and English.</p>
  <p>3. <b>Local AI</b>: a compact model for names and addresses, running on your premises. <span class="badge">in testing</span></p>
  <p>Rules are grouped into <b>packs</b> by domain (identity, finance, mobile money, secrets) and turned on by profile: a microfinance institution and a clinic have different needs.</p></div>
 <div class="prose"><h2>Two modes, predictable behaviour</h2>
  <p><b>Observation</b>: DaLoP IA measures without changing anything. Ideal to start with and for the assessment.</p>
  <p><b>Masking</b>: sensitive values are replaced before sending, and the employee gets a notification.</p>
  <p><b>If the gateway is unreachable</b>, you decide: let the message through with a warning, or block it.</p>
  <p><b>For your own applications</b>, the gateway sits in front of the OpenAI and Anthropic APIs and masks the same way.</p></div>
</div></section>
<section class="section section--ink"><div class="wrap">
 <div class="head"><span class="kicker">Shadow AI</span><h2>Know which AI tools are in use.</h2><p class="lead">The console reads your proxy or DNS logs and recognises about thirty AI services, including those the extension doesn't cover yet. Devices are pseudonymised.</p></div>
</div></section>
<section class="section"><div class="wrap grid g3">
 <div class="card">{icon('settings')}<h3>Enterprise rollout</h3><p>Extension enforced by group policy or Intune, locked settings, HTTPS gateway on the internal network, device heartbeat.</p></div>
 <div class="card">{icon('package')}<h3>Signed updates</h3><p>Rules, AI site profiles and the model arrive as signed bundles. Your server checks the signature before installing, and can roll back.</p></div>
 <div class="card">{icon('code')}<h3>Open source</h3><p>The core is published under the AGPL-3.0 licence: your teams and auditors can check what it does. <a href="{GITHUB}">See it on GitHub</a></p></div>
</div></section>
<section class="section section--sand"><div class="wrap prose">
 <h2>What isn't covered yet</h2>
 <p>We would rather say it plainly:</p>
 <ul><li>file attachments (PDF, Excel) are not scanned yet;</li><li>desktop and mobile AI apps don't go through the extension: the console spots them but cannot mask them;</li><li>the local AI for names and addresses is in testing;</li><li>AI sites change often: their profiles are updated through signed bundles.</li></ul>
 <p><a class="btn btn--main" href="{L('contact')}">Request an assessment</a></p>
</div></section>""")

def security(lang):
    L = lambda p: href(lang, p, "securite")
    if lang == "fr":
        return dict(title="Sécurité et transparence — DaLoP IA", description="Ce que DaLoP IA enregistre, ce qu'il n'enregistre jamais, et où tourne chaque élément.",
          body=head("Sécurité et transparence", "Conçu pour que vos données ne sortent pas.", "Un outil qui protège les données doit d'abord montrer ce qu'il en fait. Voici, sans détour, ce que DaLoP IA garde et ce qu'il ne garde jamais.") + f"""
<section class="section section--sand"><div class="wrap grid g2">
 <div class="card"><h3>Ce qui est enregistré</h3><ul class="checks">
  <li>La date, le site d'IA et la décision (masqué, observé, bloqué)</li><li>Les types de données détectés et leur nombre</li><li>Un identifiant d'utilisateur pseudonymisé</li><li>Le signal de présence des postes (identifiant tiré au hasard)</li></ul></div>
 <div class="card"><h3>Ce qui n'est jamais enregistré</h3><ul class="checks no">
  <li>Le texte des messages</li><li>Les valeurs détectées (numéros, RIB, montants…)</li><li>Les réponses de l'IA</li><li>L'historique de navigation des employés</li></ul></div>
</div></section>
<section class="section"><div class="wrap grid g3">
 <div class="card">{icon('server')}<h3>Tout tourne chez vous</h3><p>Extension, passerelle et console s'installent sur votre infrastructure. PsikaLab ne reçoit ni texte, ni métadonnée, ni statistique d'usage.</p></div>
 <div class="card">{icon('users')}<h3>Les employés sont informés</h3><p>Chaque poste dispose d'une page de transparence qui explique ce qui est contrôlé, dans quel mode, et à qui s'adresser.</p></div>
 <div class="card">{icon('package')}<h3>Mises à jour vérifiées</h3><p>Les paquets de règles et de modèles sont signés (Ed25519). Votre serveur refuse tout paquet dont la signature ou le contenu ne correspond pas.</p></div>
 <div class="card">{icon('code')}<h3>Code vérifiable</h3><p>Le socle est ouvert, sous licence AGPL-3.0. Vos auditeurs peuvent le lire, le tester et le compiler eux-mêmes. <a href="{GITHUB}">GitHub</a></p></div>
 <div class="card">{icon('lock')}<h3>Accès protégés</h3><p>L'extension ne parle qu'à votre passerelle, avec un jeton. La console refuse de démarrer sans mot de passe et peut être limitée à vos adresses IP.</p></div>
 <div class="card">{icon('map')}<h3>Polices et site sans traceur</h3><p>Même ce site respecte la règle : polices hébergées ici, aucun cookie, aucune mesure d'audience.</p></div>
</div></section>
<section class="section section--ink"><div class="wrap prose">
 <span class="kicker">Conformité</span><h2>Un appui pour la protection des données personnelles.</h2>
 <p class="lead">Au Cameroun, la loi n° 2024/017 relative à la protection des données à caractère personnel encadre notamment leur transfert vers l'étranger. Un prompt envoyé à un assistant d'IA hébergé hors du pays peut en être un.</p>
 <p class="muted">DaLoP IA aide à limiter ce qui sort et à documenter les usages de l'IA. Il ne remplace pas un avis juridique : faites valider votre démarche par votre responsable conformité ou votre conseil.</p>
</div></section>
<section class="section"><div class="wrap callout"><p>Une question de sécurité, un audit à mener ? Nous répondons en détail.</p><a class="btn btn--main" href="{L('contact')}">Nous écrire</a></div></section>""")
    return dict(title="Security and transparency — DaLoP IA", description="What DaLoP IA records, what it never records, and where each part runs.",
      body=head("Security and transparency", "Built so your data doesn't leave.", "A tool that protects data should first show what it does with it. Here is, plainly, what DaLoP IA keeps and what it never keeps.") + f"""
<section class="section section--sand"><div class="wrap grid g2">
 <div class="card"><h3>What is recorded</h3><ul class="checks">
  <li>Date, AI site and decision (masked, observed, blocked)</li><li>The types of data detected and how many</li><li>A pseudonymised user identifier</li><li>Device heartbeat (a randomly generated identifier)</li></ul></div>
 <div class="card"><h3>What is never recorded</h3><ul class="checks no">
  <li>Message text</li><li>Detected values (numbers, accounts, amounts…)</li><li>AI responses</li><li>Employees' browsing history</li></ul></div>
</div></section>
<section class="section"><div class="wrap grid g3">
 <div class="card">{icon('server')}<h3>Everything runs on your premises</h3><p>Extension, gateway and console are installed on your infrastructure. PsikaLab receives no text, no metadata, no usage statistics.</p></div>
 <div class="card">{icon('users')}<h3>Employees are informed</h3><p>Each device has a transparency page explaining what is checked, in which mode, and who to contact.</p></div>
 <div class="card">{icon('package')}<h3>Verified updates</h3><p>Rule and model bundles are signed (Ed25519). Your server rejects any bundle whose signature or content doesn't match.</p></div>
 <div class="card">{icon('code')}<h3>Auditable code</h3><p>The core is open source, licensed AGPL-3.0. Your auditors can read it, test it and build it themselves. <a href="{GITHUB}">GitHub</a></p></div>
 <div class="card">{icon('lock')}<h3>Protected access</h3><p>The extension only talks to your gateway, with a token. The console won't start without a password and can be restricted to your IP addresses.</p></div>
 <div class="card">{icon('map')}<h3>A tracker-free site</h3><p>Even this site follows the rule: fonts hosted here, no cookies, no analytics.</p></div>
</div></section>
<section class="section section--ink"><div class="wrap prose">
 <span class="kicker">Compliance</span><h2>Support for personal data protection.</h2>
 <p class="lead">In Cameroon, Law No. 2024/017 on the protection of personal data regulates, among other things, transfers abroad. A prompt sent to an AI assistant hosted outside the country can be one.</p>
 <p class="muted">DaLoP IA helps limit what leaves and document how AI is used. It is not legal advice: have your approach checked by your compliance officer or counsel.</p>
</div></section>
<section class="section"><div class="wrap callout"><p>A security question, an audit to run? We'll answer in detail.</p><a class="btn btn--main" href="{L('contact')}">Contact us</a></div></section>""")

def plans(lang):
    L = lambda p: href(lang, p, "offres")
    if lang == "fr":
        return dict(title="Offres — DaLoP IA", description="Communauté, diagnostic Shadow IA, abonnement Entreprise et services : les offres DaLoP IA.",
          body=head("Offres", "Commencez par mesurer, puis protégez.", "Un parcours simple : découvrir le socle libre, mesurer votre exposition, protéger vos équipes. Tarifs sur devis, en FCFA.") + f"""
<section class="section section--sand"><div class="wrap grid g2">
 <div class="card offer"><h3>Communauté</h3><p class="price">Gratuit · code ouvert</p><p>Pour les équipes techniques qui veulent évaluer ou exploiter DaLoP IA elles-mêmes.</p>
  <ul><li>Moteur de détection et règles génériques</li><li>Extension navigateur et passerelle</li><li>Console simple et page de transparence</li><li>Documentation et code sur GitHub</li></ul></div>
 <div class="card offer offer--main"><h3>Diagnostic Shadow IA</h3><p class="price">Forfait · 4 à 6 semaines</p><p>Pour savoir ce que vos équipes envoient vraiment à l'IA, sans rien bloquer.</p>
  <ul><li>Installation en mode observation sur un service ou une agence</li><li>Outils d'IA utilisés et part des requêtes à risque</li><li>Types de données exposées et services concernés</li><li>Rapport final avec recommandations</li></ul></div>
 <div class="card offer"><h3>Entreprise</h3><p class="price">Abonnement par poste et par an</p><p>Pour protéger durablement vos équipes.</p>
  <ul><li>Masquage en temps réel</li><li>Règles CEMAC et profils des sites mis à jour, signés</li><li>Console multi-sites et rapports de conformité</li><li>Déploiement par stratégie de groupe, support en français</li><li>Modules par secteur : finance d'abord, assurance et santé ensuite</li></ul></div>
 <div class="card offer"><h3>Services</h3><p class="price">Sur devis</p><p>Pour aller plus vite et embarquer les équipes.</p>
  <ul><li>Installation et intégration (annuaire, supervision de sécurité)</li><li>Sensibilisation des employés au bon usage de l'IA</li><li>Accompagnement à la conformité des usages de l'IA</li></ul></div>
</div></section>
<section class="section faq"><div class="wrap">
 <div class="head"><h2>Questions fréquentes</h2></div>
 <details><summary>Faut-il changer d'assistant d'IA ?</summary><p>Non. Vos équipes gardent ChatGPT, Claude, Gemini ou Copilot. DaLoP IA agit au moment de l'envoi.</p></details>
 <details><summary>Que se passe-t-il si la passerelle ne répond pas ?</summary><p>Vous choisissez le comportement : laisser passer le message avec un avertissement, ou bloquer l'envoi jusqu'au retour de la passerelle.</p></details>
 <details><summary>Les employés peuvent-ils désactiver l'extension ?</summary><p>En déploiement entreprise, l'extension est imposée par stratégie de groupe et ses réglages sont verrouillés. La console signale aussi les postes qui ne répondent plus.</p></details>
 <details><summary>Nos données passent-elles par PsikaLab ?</summary><p>Jamais. Tout tourne sur votre infrastructure. Nous n'envoyons que des mises à jour signées de règles et de modèles.</p></details>
 <details><summary>Comment sont fixés les prix ?</summary><p>Sur devis, en FCFA, selon le nombre de postes et les modules. Le diagnostic est un forfait connu à l'avance.</p></details>
</div></section>
<section class="section section--ink"><div class="wrap callout" style="background:transparent;border-color:var(--ink-line)"><h2>Parlons de votre contexte.</h2><a class="btn btn--main" href="{L('contact')}">Demander un diagnostic</a></div></section>""")
    return dict(title="Plans — DaLoP IA", description="Community, Shadow AI assessment, Enterprise subscription and services: DaLoP IA plans.",
      body=head("Plans", "Measure first, then protect.", "A simple path: try the free core, measure your exposure, protect your teams. Pricing on quote, in FCFA.") + f"""
<section class="section section--sand"><div class="wrap grid g2">
 <div class="card offer"><h3>Community</h3><p class="price">Free · open source</p><p>For technical teams who want to evaluate or run DaLoP IA themselves.</p>
  <ul><li>Detection engine and generic rules</li><li>Browser extension and gateway</li><li>Basic console and transparency page</li><li>Documentation and code on GitHub</li></ul></div>
 <div class="card offer offer--main"><h3>Shadow AI assessment</h3><p class="price">Fixed fee · 4 to 6 weeks</p><p>Find out what your teams really send to AI, without blocking anything.</p>
  <ul><li>Installed in observation mode for one department or branch</li><li>AI tools in use and share of risky requests</li><li>Types of data exposed and departments involved</li><li>Final report with recommendations</li></ul></div>
 <div class="card offer"><h3>Enterprise</h3><p class="price">Per device, per year</p><p>Lasting protection for your teams.</p>
  <ul><li>Real-time masking</li><li>Signed, up-to-date CEMAC rules and site profiles</li><li>Multi-site console and compliance reports</li><li>Group-policy rollout, support in French and English</li><li>Industry modules: finance first, then insurance and healthcare</li></ul></div>
 <div class="card offer"><h3>Services</h3><p class="price">On quote</p><p>Go faster and bring your teams along.</p>
  <ul><li>Installation and integration (directory, security monitoring)</li><li>Staff awareness on safe use of AI</li><li>Support on compliant use of AI</li></ul></div>
</div></section>
<section class="section faq"><div class="wrap">
 <div class="head"><h2>Frequently asked questions</h2></div>
 <details><summary>Do we have to switch AI assistants?</summary><p>No. Your teams keep ChatGPT, Claude, Gemini or Copilot. DaLoP IA acts at the moment of sending.</p></details>
 <details><summary>What happens if the gateway is unreachable?</summary><p>You choose: let the message through with a warning, or block sending until the gateway is back.</p></details>
 <details><summary>Can employees turn the extension off?</summary><p>In an enterprise rollout, the extension is enforced by group policy and its settings are locked. The console also flags devices that stop responding.</p></details>
 <details><summary>Does our data go through PsikaLab?</summary><p>Never. Everything runs on your infrastructure. We only send signed updates of rules and models.</p></details>
 <details><summary>How is pricing set?</summary><p>On quote, in FCFA, based on the number of devices and modules. The assessment is a fixed fee agreed upfront.</p></details>
</div></section>
<section class="section section--ink"><div class="wrap callout" style="background:transparent;border-color:var(--ink-line)"><h2>Let's talk about your context.</h2><a class="btn btn--main" href="{L('contact')}">Request an assessment</a></div></section>""")

def about(lang):
    L = lambda p: href(lang, p, "a-propos")
    if lang == "fr":
        return dict(title="À propos — DaLoP IA", description="DaLoP IA est conçu par PsikaLab, un laboratoire d'IA, de fintech et de cybersécurité basé à Yaoundé.",
          body=head("À propos", "Conçu à Yaoundé, pour les organisations d'Afrique centrale.", "DaLoP IA est un produit de PsikaLab, un laboratoire d'IA, de fintech et de cybersécurité basé à Yaoundé.") + f"""
<section class="section section--sand"><div class="wrap split">
 <div class="prose"><h2>Pourquoi ce nom</h2><p>DaLoP vient de <b>DLP</b>, <i>Data Loss Prevention</i> : la prévention des fuites de données. La barre ocre qui remplace le « o » dans le logo, c'est exactement ce que fait le produit : masquer la valeur sensible, garder le sens.</p>
  <h2 style="margin-top:16px">Pourquoi maintenant</h2><p>Les assistants d'IA sont entrés dans les bureaux plus vite que les règles pour les encadrer. Les grandes solutions de protection existent, mais elles sont pensées pour d'autres marchés, d'autres formats de données et d'autres budgets.</p></div>
 <div class="prose"><h2>Nos principes</h2><ul>
  <li><b>Local d'abord</b> : vos données ne quittent pas votre infrastructure.</li>
  <li><b>Honnêteté</b> : nous disons ce qui fonctionne aujourd'hui et ce qui est en test.</li>
  <li><b>Code ouvert</b> : la confiance se vérifie, elle ne se demande pas.</li>
  <li><b>Conçu ici</b> : formats CEMAC, mobile money, français et anglais.</li></ul></div>
</div></section>
<section class="section"><div class="wrap split">
 <div class="prose"><span class="kicker">Fondateur</span><h2>Yves Fouda Ondoa</h2><p>Fondateur de PsikaLab, ingénieur logiciel et auditeur des systèmes d'information. Il conçoit DaLoP IA à partir du terrain : les contraintes réelles des DSI et des auditeurs des institutions financières de la région.</p></div>
 <div class="card"><h3>Devenir organisation pilote</h3><p>Nous cherchons quelques organisations pour tester DaLoP IA en conditions réelles : banque, microfinance, assurance, santé. Vous obtenez le diagnostic, nous obtenons vos retours.</p><p><a class="btn btn--main" href="{L('contact')}">Nous contacter</a></p></div>
</div></section>""")
    return dict(title="About — DaLoP IA", description="DaLoP IA is built by PsikaLab, an AI, fintech and cybersecurity lab based in Yaoundé.",
      body=head("About", "Built in Yaoundé, for organisations in Central Africa.", "DaLoP IA is a product of PsikaLab, an AI, fintech and cybersecurity lab based in Yaoundé, Cameroon.") + f"""
<section class="section section--sand"><div class="wrap split">
 <div class="prose"><h2>Why the name</h2><p>DaLoP comes from <b>DLP</b>, <i>Data Loss Prevention</i>. The ochre bar replacing the “o” in the logo is exactly what the product does: mask the sensitive value, keep the meaning.</p>
  <h2 style="margin-top:16px">Why now</h2><p>AI assistants arrived in offices faster than the rules to govern them. Large protection suites exist, but they are built for other markets, other data formats and other budgets.</p></div>
 <div class="prose"><h2>Our principles</h2><ul>
  <li><b>Local first</b>: your data never leaves your infrastructure.</li>
  <li><b>Honesty</b>: we say what works today and what is still in testing.</li>
  <li><b>Open source</b>: trust should be verifiable, not requested.</li>
  <li><b>Built here</b>: CEMAC formats, mobile money, French and English.</li></ul></div>
</div></section>
<section class="section"><div class="wrap split">
 <div class="prose"><span class="kicker">Founder</span><h2>Yves Fouda Ondoa</h2><p>Founder of PsikaLab, software engineer and information systems auditor. He designs DaLoP IA from the field: the real constraints of IT managers and auditors in the region's financial institutions.</p></div>
 <div class="card"><h3>Become a pilot organisation</h3><p>We are looking for a few organisations to test DaLoP IA in real conditions: banking, microfinance, insurance, healthcare. You get the assessment, we get your feedback.</p><p><a class="btn btn--main" href="{L('contact')}">Contact us</a></p></div>
</div></section>""")

def contact(lang):
    if lang == "fr":
        f = dict(name="Nom et prénom", org="Organisation", role="Fonction", mail="E-mail professionnel", tel="Téléphone",
                 sector="Secteur", sectors=["Banque", "Microfinance", "Assurance", "Santé", "Administration", "Autre"],
                 size="Nombre de postes", sizes=["Moins de 50", "50 à 200", "200 à 1 000", "Plus de 1 000"],
                 interest="Ce qui vous intéresse", interests=["Diagnostic Shadow IA", "Abonnement Entreprise", "Devenir organisation pilote", "Investissement ou partenariat", "Autre question"],
                 msg="Votre message", opt="(facultatif)", send="Préparer l'e-mail", subject="Demande DaLoP IA",
                 note=f"Ce bouton ouvre votre messagerie avec un e-mail prérempli vers {EMAIL}. Ce site n'envoie et ne stocke rien.",
                 direct="Vous préférez écrire directement ?", choose="Choisir…")
        h = head("Contact", "Demander un diagnostic.", "Décrivez votre organisation en quelques mots. Nous revenons vers vous rapidement, en français ou en anglais.")
    else:
        f = dict(name="Full name", org="Organisation", role="Job title", mail="Work email", tel="Phone",
                 sector="Industry", sectors=["Banking", "Microfinance", "Insurance", "Healthcare", "Public sector", "Other"],
                 size="Number of devices", sizes=["Fewer than 50", "50 to 200", "200 to 1,000", "More than 1,000"],
                 interest="What you are interested in", interests=["Shadow AI assessment", "Enterprise subscription", "Becoming a pilot organisation", "Investment or partnership", "Other question"],
                 msg="Your message", opt="(optional)", send="Prepare the email", subject="DaLoP IA enquiry",
                 note=f"This button opens your email app with a pre-filled message to {EMAIL}. This site sends and stores nothing.",
                 direct="Prefer to write directly?", choose="Choose…")
        h = head("Contact", "Request an assessment.", "Tell us about your organisation in a few words. We'll get back to you quickly, in French or English.")
    opts = lambda xs: f'<option value="">{f["choose"]}</option>' + "".join(f"<option>{x}</option>" for x in xs)
    return dict(title=("Contact — DaLoP IA"), description=f["note"],
      body=h + f"""
<section class="section section--sand"><div class="wrap split">
 <form class="contact card" data-to="{EMAIL}" data-subject="{f['subject']}" novalidate>
  <label>{f['name']}<input name="nom" data-label="{f['name']}" autocomplete="name" required></label>
  <label>{f['org']}<input name="organisation" data-label="{f['org']}" autocomplete="organization" required></label>
  <label><span>{f['role']} <span class="opt">{f['opt']}</span></span><input name="fonction" data-label="{f['role']}" autocomplete="organization-title"></label>
  <label>{f['mail']}<input name="email" type="email" data-label="{f['mail']}" autocomplete="email" required></label>
  <label><span>{f['tel']} <span class="opt">{f['opt']}</span></span><input name="telephone" type="tel" data-label="{f['tel']}" autocomplete="tel"></label>
  <label>{f['sector']}<select name="secteur" data-label="{f['sector']}" required>{opts(f['sectors'])}</select></label>
  <label><span>{f['size']} <span class="opt">{f['opt']}</span></span><select name="postes" data-label="{f['size']}">{opts(f['sizes'])}</select></label>
  <label>{f['interest']}<select name="interet" data-label="{f['interest']}" required>{opts(f['interests'])}</select></label>
  <label class="full"><span>{f['msg']} <span class="opt">{f['opt']}</span></span><textarea name="message" data-label="{f['msg']}"></textarea></label>
  <div class="full actions" style="align-items:center"><button class="btn btn--main" type="submit">{f['send']}</button></div>
  <p class="full form-note">{f['note']}</p>
 </form>
 <div class="prose"><h2>{f['direct']}</h2><p>{icon('mail')}</p><p><a href="mailto:{EMAIL}" style="font-size:20px;font-weight:600">{EMAIL}</a></p><p class="muted">PsikaLab · Yaoundé, Cameroun</p></div>
</div></section>""")

def privacy(lang):
    if lang == "fr":
        return dict(title="Confidentialité — DaLoP IA", description="Ce site ne dépose aucun cookie et ne contient aucun traceur.",
          body=head("Confidentialité", "Ce site ne vous suit pas.", "Un produit de protection des données se doit d'avoir un site exemplaire.") + f"""
<section class="section section--sand"><div class="wrap prose">
 <ul><li><b>Aucun cookie</b>, aucune mesure d'audience, aucun pixel publicitaire.</li>
 <li><b>Aucun appel à un service tiers</b> : les polices et les images sont hébergées avec le site.</li>
 <li><b>Le formulaire de contact</b> n'envoie rien : il prépare un e-mail dans votre propre messagerie. Ce que vous nous écrivez n'est utilisé que pour vous répondre.</li>
 <li><b>Responsable</b> : PsikaLab, Yaoundé, Cameroun. Pour toute question ou pour faire supprimer vos échanges : <a href="mailto:{EMAIL}">{EMAIL}</a>.</li></ul>
 <p class="muted">Le produit DaLoP IA, installé chez nos clients, suit les mêmes principes : voir la page <a href="{href(lang, 'securite', 'confidentialite')}">Sécurité et transparence</a>.</p>
</div></section>""")
    return dict(title="Privacy — DaLoP IA", description="This site sets no cookies and contains no trackers.",
      body=head("Privacy", "This site doesn't track you.", "A data protection product should have an exemplary website.") + f"""
<section class="section section--sand"><div class="wrap prose">
 <ul><li><b>No cookies</b>, no analytics, no advertising pixels.</li>
 <li><b>No third-party calls</b>: fonts and images are hosted with the site.</li>
 <li><b>The contact form</b> sends nothing: it prepares an email in your own email app. What you write to us is used only to reply to you.</li>
 <li><b>Controller</b>: PsikaLab, Yaoundé, Cameroon. For any question or to have your messages deleted: <a href="mailto:{EMAIL}">{EMAIL}</a>.</li></ul>
 <p class="muted">The DaLoP IA product, installed at our clients, follows the same principles: see <a href="{href(lang, 'securite', 'confidentialite')}">Security and transparency</a>.</p>
</div></section>""")

BUILDERS = {"index": home, "produit": product, "securite": security, "offres": plans, "a-propos": about,
            "contact": contact, "confidentialite": privacy}

def main():
    (SITE / "en").mkdir(exist_ok=True)
    for lang in ("fr", "en"):
        for page in PAGES:
            c = BUILDERS[page](lang)
            out = SITE / (f"{page}.html" if lang == "fr" else f"en/{EN[page]}.html")
            out.write_text(layout(lang, page, c["title"], c["description"], c["body"]), encoding="utf-8")
            print("écrit", out.relative_to(SITE))

if __name__ == "__main__":
    main()
