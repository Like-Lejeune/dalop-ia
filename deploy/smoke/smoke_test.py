# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests de fumée : vérifient qu'un déploiement fonctionne réellement, de bout en bout.

Lancés automatiquement par deploy.ps1 / deploy.sh, ou à la main :
    python deploy/smoke/smoke_test.py --engine http://127.0.0.1:8080 --gateway http://127.0.0.1:8090 \
        --provider http://127.0.0.1:9000 --events-file deploy/local/.run/logs/events.jsonl

Sans --provider (fournisseurs réels), seuls les contrôles qui n'appellent pas l'IA sont faits :
aucun coût, aucune donnée envoyée.
Code de sortie : 0 si tout passe, 1 sinon.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Callable

import httpx

# Données fictives utilisées pendant les tests.
PHONE = "+237 699 12 34 56"
AMOUNT = "2 500 000 FCFA"
EMAIL = "a.ngono@mboa-test.cm"
SECRET = "AKIAIOSFODNN7EXAMPLE"
PROMPT = f"Rappelle Mme Ngono au {PHONE} pour son virement de {AMOUNT}, email {EMAIL}"
RAW_VALUES = ["699 12 34 56", "2 500 000", EMAIL, SECRET]

results: list[tuple[str, bool, str]] = []


def check(name: str) -> Callable[[Callable[[], str | None]], None]:
    def run(fn: Callable[[], str | None]) -> None:
        try:
            info = fn() or ""
            results.append((name, True, info))
            print(f"  ok     {name}" + (f"  ({info})" if info else ""))
        except Exception as exc:  # noqa: BLE001
            results.append((name, False, str(exc)))
            print(f"  ÉCHEC  {name} : {exc}")
            if "--verbose" in sys.argv:
                traceback.print_exc()
    return run


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", default="http://127.0.0.1:8080")
    parser.add_argument("--gateway", default="http://127.0.0.1:8090")
    parser.add_argument("--provider", default=None, help="URL du fournisseur simulé (absent = fournisseurs réels)")
    parser.add_argument("--events-file", default=None)
    parser.add_argument("--admin", default=None, help="URL de la console d'administration (si activée)")
    parser.add_argument("--admin-user", default=os.getenv("DLP_ADMIN_USER", "admin"))
    parser.add_argument("--admin-password", default=os.getenv("DLP_ADMIN_PASSWORD", ""))
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    http = httpx.Client(timeout=30)
    print("\nTests de fumée")

    # ------------------------------ Moteur -------------------------------- #
    @check("moteur : /health")
    def _():
        body = http.get(f"{args.engine}/health").json()
        expect(body["status"] == "ok", f"statut {body}")
        return f"couches {body['layers']}"

    @check("moteur : détection et masquage")
    def _():
        body = http.post(f"{args.engine}/v1/scan", json={"content": PROMPT, "options": {"return_redacted": True}}).json()
        types = sorted({f["type"] for f in body["findings"]})
        expect({"CM_PHONE", "AMOUNT", "EMAIL"} <= set(types), f"types trouvés : {types}")
        expect(PHONE not in body["redacted"], "le téléphone n'est pas masqué")
        return f"{len(body['findings'])} détections en {body['latency_ms']} ms"

    # ----------------------------- Passerelle ----------------------------- #
    @check("passerelle : /health")
    def _():
        body = http.get(f"{args.gateway}/health").json()
        expect(body["status"] == "ok", f"statut {body}")
        return f"mode {body['mode']}, bloque {', '.join(body['block_types'])}"

    if args.provider:
        http.post(f"{args.provider}/_reset")

    @check("passerelle : secret bloqué, jamais transmis")
    def _():
        r = http.post(f"{args.gateway}/openai/v1/chat/completions", headers={"Authorization": "Bearer sk-test"},
                      json={"model": "x", "messages": [{"role": "user", "content": f"ma clé {SECRET} plante"}]})
        expect(r.status_code == 403, f"code HTTP {r.status_code}")
        if args.provider:
            expect(http.get(f"{args.provider}/_received").json() == [], "le fournisseur a reçu la requête")
        return "403"

    if args.provider:
        import anthropic
        import openai

        oa = openai.OpenAI(api_key="sk-test-local", base_url=f"{args.gateway}/openai/v1", max_retries=0)
        an = anthropic.Anthropic(api_key="sk-ant-test-local", base_url=f"{args.gateway}/anthropic", max_retries=0)
        messages = [{"role": "user", "content": PROMPT}]

        def restored(text: str) -> None:
            expect(text == f"Reçu : {PROMPT}", f"réponse inattendue : {text!r}")

        @check("OpenAI (SDK officiel) : réponse restaurée")
        def _():
            restored(oa.chat.completions.create(model="gpt-test", messages=messages).choices[0].message.content)

        @check("OpenAI : streaming restauré (jetons coupés)")
        def _():
            stream = oa.chat.completions.create(model="gpt-test", messages=messages, stream=True)
            restored("".join(c.choices[0].delta.content or "" for c in stream if c.choices))

        @check("Anthropic (SDK officiel) : réponse restaurée")
        def _():
            restored(an.messages.create(model="claude-test", max_tokens=50, messages=messages).content[0].text)

        @check("Anthropic : streaming restauré (jetons coupés)")
        def _():
            with an.messages.stream(model="claude-test", max_tokens=50, messages=messages) as stream:
                restored("".join(stream.text_stream))

        @check("fournisseur : n'a reçu que des jetons")
        def _():
            received = http.get(f"{args.provider}/_received").json()
            expect(len(received) == 4, f"{len(received)} requêtes reçues au lieu de 4")
            dump = json.dumps(received, ensure_ascii=False)
            leaked = [v for v in RAW_VALUES if v in dump]
            expect(not leaked, f"valeurs en clair chez le fournisseur : {leaked}")
            return received[0]["messages"][-1]["content"]

    # ------------------------------ Événements ---------------------------- #
    if args.events_file:
        @check("événements : écrits, sans contenu sensible")
        def _():
            path = Path(args.events_file)
            for _ in range(20):  # laisse le temps au journal d'être écrit
                if path.exists() and path.stat().st_size > 0:
                    break
                time.sleep(0.1)
            expect(path.exists(), f"fichier absent : {path}")
            text = path.read_text(encoding="utf-8")
            lines = [json.loads(line) for line in text.splitlines() if line.strip()]
            expect(any(e["action"] == "block" for e in lines), "aucun événement de blocage")
            leaked = [v for v in RAW_VALUES if v in text]
            expect(not leaked, f"valeurs en clair dans les événements : {leaked}")
            return f"{len(lines)} événements"

    # ------------------------------------------------- Extension navigateur
    token = os.getenv("DLP_EXTENSION_TOKEN", "")
    if token:
        @check("navigateur : route protégée par le jeton")
        def _():
            r = http.post(f"{args.gateway}/dlp/v1/browser/inspect", json={"content": "x", "site": "test"})
            expect(r.status_code == 401, f"code HTTP {r.status_code} sans jeton")

        @check("navigateur : données masquées avant l'envoi (ou signalées en mode observation)")
        def _():
            r = http.post(f"{args.gateway}/dlp/v1/browser/inspect", headers={"X-DLP-Extension-Token": token},
                          json={"content": PROMPT, "site": "smoke-test.local", "trigger": "submit"})
            body = r.json()
            expected = {"mask": "redact", "observe": "monitor"}.get(body.get("mode"))
            expect(r.status_code == 200 and body["action"] == expected, f"réponse {r.status_code} {body}")
            if body["mode"] == "mask":
                expect(body["redacted_content"] and "[TELEPHONE_1]" in body["redacted_content"],
                       f"texte masqué inattendu : {body['redacted_content']}")
            leaked = [v for v in RAW_VALUES if v in r.text]
            expect(not leaked, f"valeurs renvoyées en clair : {leaked}")
            return f"mode {body['mode']} : " + ", ".join(f["label"] for f in body["findings"])

        @check("navigateur : signal de présence accepté")
        def _():
            r = http.post(f"{args.gateway}/dlp/v1/browser/heartbeat", headers={"X-DLP-Extension-Token": token},
                          json={"device_id": "smoke-test-0001", "extension_version": "smoke"})
            expect(r.status_code == 200, f"réponse {r.status_code}")
            return f"panne de passerelle : envoi {'bloqué' if r.json()['fail_mode'] == 'closed' else 'autorisé'}"

        @check("navigateur : page d'essai disponible")
        def _():
            expect(http.get(f"{args.gateway}/dlp-test/").status_code == 200, "page /dlp-test/ absente")

    @check("transparence : écran des employés disponible")
    def _():
        page = http.get(f"{args.gateway}/transparence")
        data = http.get(f"{args.gateway}/dlp/v1/transparency").json()
        expect(page.status_code == 200 and "jamais enregistré" in page.text, f"page /transparence : {page.status_code}")
        expect(data["packs"] and data["protected_types"], "aucun pack ni type annoncé")
        return f"{len(data['packs'])} packs, {len(data['protected_types'])} types protégés"

    # --------------------------------------------------------------- Console
    if args.admin:
        auth = (args.admin_user, args.admin_password)

        @check("console : accès refusé sans mot de passe")
        def _():
            expect(http.get(f"{args.admin}/").status_code == 401, "page accessible sans authentification")
            expect(http.get(f"{args.admin}/api/summary").status_code == 401, "API accessible sans authentification")

        @check("console : tableau de bord accessible")
        def _():
            r = http.get(f"{args.admin}/", auth=auth)
            expect(r.status_code == 200 and "DaLoP IA" in r.text, f"code HTTP {r.status_code}")
            expect("Content-Security-Policy" in r.headers, "en-têtes de sécurité absents")

        @check("console : chiffres cohérents avec le journal")
        def _():
            summary = http.get(f"{args.admin}/api/summary", params={"period": "all"}, auth=auth).json()
            if args.events_file:
                lines = [l for l in Path(args.events_file).read_text(encoding="utf-8").splitlines() if l.strip()]
                beats = sum(1 for l in lines if '"event_type": "heartbeat"' in l)
                requests = len(lines) - beats  # les signaux de présence ne sont pas des requêtes
                expect(summary["kpis"]["total"] == requests,
                       f"{summary['kpis']['total']} requêtes affichées pour {requests} événements")
                devices = http.get(f"{args.admin}/api/devices", auth=auth).json()
                expect(devices["total"] >= (1 if beats else 0), "signal de présence absent de la console")
            events = http.get(f"{args.admin}/api/events", params={"period": "all"}, auth=auth).text
            leaked = [v for v in RAW_VALUES if v in events]
            expect(not leaked, f"valeurs en clair dans la console : {leaked}")
            return f"{summary['kpis']['total']} requêtes, {summary['kpis']['block']} bloquée(s)"

    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n{passed}/{len(results)} contrôles réussis")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
