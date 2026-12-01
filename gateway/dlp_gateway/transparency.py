# SPDX-License-Identifier: AGPL-3.0-or-later
"""Écran de transparence pour les employés.

GET /transparence           page lisible par tous les employés (HTML, sans script)
GET /dlp/v1/transparency    les mêmes informations en JSON

Un outil qui regarde ce que les employés envoient aux assistants d'IA doit dire clairement ce
qu'il contrôle, ce qu'il garde et ce qu'il ne garde jamais. Tout ce qui est affiché ici est
calculé à partir de la configuration réelle (packs chargés, mode, journal) : la page ne peut
pas promettre autre chose que ce que fait la passerelle.
"""

from __future__ import annotations

from html import escape

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from dlp_engine.layers.rules import RulesDetector
from dlp_engine.models import label_of, severity_of

from .config import Settings

#: Sites où l'extension intervient (même liste que extension/manifest.json).
MONITORED_SITES = [
    "chatgpt.com", "chat.openai.com", "claude.ai", "gemini.google.com", "copilot.microsoft.com",
    "chat.mistral.ai", "chat.deepseek.com", "perplexity.ai", "poe.com",
]

RECORDED = [
    "la date et l'heure de l'envoi",
    "le site d'IA concerné (ex. chatgpt.com)",
    "les types de données détectés et leur nombre (ex. « Téléphone : 1 »)",
    "la décision prise (laissé passer, masqué, bloqué)",
    "un identifiant d'utilisateur pseudonymisé (une empreinte, pas votre nom)",
    "toutes les 5 minutes, un signal indiquant que l'extension est active (identifiant de poste tiré au hasard)",
    "si l'organisation l'active : la liste des services d'IA consultés depuis le réseau, d'après les journaux "
    "DNS ou proxy (nom du service et poste pseudonymisé, jamais le contenu)",
]

NEVER_RECORDED = [
    "le texte de vos messages",
    "les valeurs détectées (numéros, RIB, mots de passe…)",
    "les réponses des assistants d'IA",
    "votre historique de navigation : l'extension n'agit que sur les sites listés ci-dessous",
]

MODE_TEXT = {
    "mask": ("Masquage", "Avant l'envoi, les données sensibles sont remplacées par des jetons comme "
                         "[TELEPHONE_1]. L'assistant d'IA ne reçoit jamais les valeurs d'origine."),
    "observe": ("Observation", "Rien n'est modifié : l'extension vous signale les données sensibles "
                               "détectées, et le message part tel quel."),
}


def transparency_data(app: FastAPI, settings: Settings) -> dict:
    packs, extra_types = [], set()
    for detector in app.state.engine.detectors:
        if isinstance(detector, RulesDetector):
            for pack in detector.packs:
                packs.append({
                    "id": pack.id, "name": pack.name, "version": pack.version, "description": pack.description,
                    "types": [{"type": t, "label": label_of(t)} for t in pack.types],
                })
            if not detector.packs:  # reconnaisseurs fournis directement (tests, intégrations)
                extra_types |= detector.supported_types
        else:  # couches d'IA locales (NER...) : on liste les types qu'elles savent reconnaître
            extra_types |= set(getattr(detector, "supported_types", ()) or ())
    types = {t["type"] for p in packs for t in p["types"]} | extra_types
    ordered = sorted(types, key=lambda t: (-severity_of(t).rank, label_of(t)))
    mode_label, mode_text = MODE_TEXT.get(settings.browser_mode, MODE_TEXT["mask"])
    bundle = _active_bundle()
    return {
        "product": "DaLoP IA",
        "organization": settings.org_name or None,
        "privacy_contact": settings.privacy_contact or None,
        "browser_mode": settings.browser_mode,
        "browser_mode_label": mode_label,
        "browser_mode_text": mode_text,
        "analysis": "locale : le texte est analysé sur ce poste ou ce serveur, sans service externe",
        "packs": packs,
        "signed_bundle": bundle,
        "protected_types": [{"type": t, "label": label_of(t), "severity": severity_of(t).value} for t in ordered],
        "recorded": RECORDED,
        "never_recorded": NEVER_RECORDED,
        "monitored_sites": MONITORED_SITES,
    }


def _active_bundle() -> dict | None:
    """Paquet signé actif (nom, version), s'il y en a un : l'employé voit quelle version tourne."""
    import json
    import os
    from pathlib import Path
    root = os.getenv("DLP_PAQUETS_DIR", "").strip()
    try:
        return json.loads((Path(root) / "actif.json").read_text(encoding="utf-8")) if root else None
    except (OSError, ValueError):
        return None


def _li(items) -> str:
    return "".join(f"<li>{escape(i)}</li>" for i in items)


def render_html(data: dict) -> str:
    org = escape(data["organization"] or "Votre organisation")
    contact = data["privacy_contact"]
    contact_html = (f"<p style=\"margin:0\">Pour toute question ou contestation, contactez <strong>{escape(contact)}</strong>.</p>"
                    if contact else "<p style=\"margin:0\">Adressez-vous à votre service informatique.</p>")
    types_html = "".join(
        f'<li><span class="sev {escape(t["severity"])}"></span>{escape(t["label"])}</li>'
        for t in data["protected_types"])
    packs_html = "".join(
        f"<li><strong>{escape(p['name'])}</strong> <span class=\"muted\">v{escape(p['version'])}</span>"
        + (f"<br><span class=\"muted\">{escape(p['description'])}</span>" if p["description"] else "") + "</li>"
        for p in data["packs"])
    b = data.get("signed_bundle")
    bundle_html = (f'<p class="muted" style="margin:8px 0 0">Paquet de règles signé par l\'éditeur : '
                   f'{escape(b["nom"])} {escape(b["version"])}.</p>') if b else ""
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Transparence — DaLoP IA</title>
<link rel="icon" href="data:,">
<style>
  :root {{ --ink:#191919; --ink-2:#5f5f5f; --bg:#f8f8f7; --card:#fff; --line:rgba(11,11,11,.1); --accent:#00b894; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --ink:#efefef; --ink-2:#a3a3a3; --bg:#121212; --card:#1b1b1b; --line:rgba(255,255,255,.12); }} }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink); font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif; }}
  main {{ max-width:760px; margin:0 auto; padding:32px 20px 48px; }}
  h1 {{ font-size:24px; margin:0 0 6px; }}
  h2 {{ font-size:16px; margin:0 0 10px; }}
  .lead {{ color:var(--ink-2); margin:0 0 24px; }}
  section {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:18px 20px; margin-bottom:14px; }}
  .mode {{ border-left:4px solid var(--accent); }}
  .pill {{ display:inline-block; font-size:12px; font-weight:600; padding:2px 10px; border-radius:99px; background:var(--accent); color:#fff; margin-left:6px; vertical-align:2px; }}
  ul {{ margin:0; padding-left:20px; }}
  li {{ margin:3px 0; }}
  .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; }}
  @media (max-width:640px) {{ .grid {{ grid-template-columns:1fr; }} }}
  .grid section {{ margin:0; }}
  .yes h2::before {{ content:"✓ "; color:#257de0; }}
  .no h2::before {{ content:"✕ "; color:#f47230; }}
  .types {{ list-style:none; padding:0; display:grid; grid-template-columns:1fr 1fr; gap:2px 16px; }}
  .sev {{ display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:8px; background:#a3a3a3; }}
  .sev.critical {{ background:#dc3c3d; }} .sev.high {{ background:#f18a59; }} .sev.medium {{ background:#fbb315; }}
  .muted {{ color:var(--ink-2); font-size:13px; }}
  code {{ font-size:13px; }}
  footer {{ color:var(--ink-2); font-size:13px; margin-top:20px; }}
</style>
</head>
<body>
<main>
  <h1>Ce que DaLoP IA contrôle</h1>
  <p class="lead">{org} protège les données sensibles envoyées aux assistants d'IA (ChatGPT, Claude, Gemini…).
    Voici exactement ce que fait l'outil installé sur votre poste.</p>

  <section class="mode">
    <h2>Mode actuel <span class="pill">{escape(data["browser_mode_label"])}</span></h2>
    <p style="margin:0">{escape(data["browser_mode_text"])}</p>
    <p class="muted" style="margin:8px 0 0">Analyse {escape(data["analysis"])}.</p>
  </section>

  <div class="grid">
    <section class="yes"><h2>Ce qui est enregistré</h2><ul>{_li(data["recorded"])}</ul></section>
    <section class="no"><h2>Ce qui n'est jamais enregistré</h2><ul>{_li(data["never_recorded"])}</ul></section>
  </div>
  <div style="height:14px"></div>

  <section>
    <h2>Données protégées</h2>
    <ul class="types">{types_html}</ul>
  </section>

  <section>
    <h2>Sites concernés</h2>
    <p style="margin:0">{escape(", ".join(data["monitored_sites"]))}.</p>
    <p class="muted" style="margin:6px 0 0">Sur tous les autres sites, l'extension ne lit rien.</p>
  </section>

  <section>
    <h2>Règles actives</h2>
    <ul>{packs_html or "<li>Aucun pack chargé.</li>"}</ul>
    {bundle_html}
    <p class="muted" style="margin:8px 0 0">Les règles sont ouvertes et publiques (licence AGPL-3.0) :
      chacun peut vérifier ce qu'elles détectent.</p>
  </section>

  <section>
    <h2>Une question ?</h2>
    {contact_html}
  </section>

  <footer>DaLoP IA — logiciel libre développé par PsikaLab. Données au format JSON :
    <code>/dlp/v1/transparency</code></footer>
</main>
</body>
</html>"""


def register_transparency_routes(app: FastAPI, settings: Settings) -> None:
    @app.get("/dlp/v1/transparency")
    def transparency_json() -> dict:
        return transparency_data(app, settings)

    @app.get("/transparence", include_in_schema=False, response_class=HTMLResponse)
    def transparency_page() -> HTMLResponse:
        return HTMLResponse(render_html(transparency_data(app, settings)), headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        })
