# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repérage des outils d'IA utilisés dans l'organisation (« Shadow AI »).

Lit des journaux réseau déjà produits par l'organisation et les compare au catalogue ouvert
des services d'IA (catalogue/services-ia.yaml). Aucun contenu n'est lu : seulement les noms de
domaine demandés et l'adresse du poste qui les demande.

Formats reconnus, ligne par ligne (un même fichier peut les mélanger) :
  - journal d'accès Squid (format natif) ;
  - journal de débogage du serveur DNS Windows (« (7)chatgpt(3)com(0) ») ;
  - toute ligne de texte ou de CSV contenant un nom de domaine ou une URL (pare-feu, pfSense,
    Unbound, exports SIEM...) : la première adresse IPv4 de la ligne est prise pour le poste.

Usage :
  python -m dlp_admin.discovery journal1.log [journal2.log ...] [--out discovery.json]
Le résultat (JSON) est affiché par la console, section « Outils d'IA repérés ».
Les adresses des postes sont pseudonymisées avec DLP_USER_HASH_KEY quand elle est définie.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator

import yaml

CATALOGUE = Path(__file__).parent / "catalogue" / "services-ia.yaml"

_IPV4 = re.compile(r"(?<![\d.])((?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3})(?![\d.])")
_URL_HOST = re.compile(r"(?:[a-z][a-z0-9+.-]*://)?(?:[^/\s@]+@)?([a-z0-9-]+(?:\.[a-z0-9-]+)+)(?::\d+)?", re.I)
_DOMAIN = re.compile(r"(?<![\w.-])((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24})\.?(?![\w-])", re.I)
_WINDNS = re.compile(r"((?:\(\d+\)[A-Za-z0-9-]+)+\(0\))")
_SQUID = re.compile(r"^\d{9,11}\.\d{3}\s+\d+\s+(\S+)\s+\S+/\d{3}\s+\d+\s+(\S+)\s+(\S+)\s+(\S+)")
# Mots qui trahissent souvent un service d'IA absent du catalogue : à examiner par un humain.
_SUSPECT = re.compile(r"(^|[.-])(ai|gpt|llm|chat|copilot|assistant|genai)([.-]|$)", re.I)
_NOT_DOMAINS = {"localhost"}


@dataclass(frozen=True)
class Service:
    id: str
    name: str
    vendor: str
    category: str
    covered: bool
    domains: tuple[str, ...]


@dataclass
class Hit:
    domain: str
    client: str | None
    user: str | None = None


def load_catalogue(path: Path = CATALOGUE) -> list[Service]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    services = []
    for raw in data["services"]:
        services.append(Service(id=raw["id"], name=raw["name"], vendor=raw["vendor"], category=raw["category"],
                                covered=bool(raw.get("covered")),
                                domains=tuple(d.lower().strip(".") for d in raw["domains"])))
    return services


class Matcher:
    """Retrouve le service d'un domaine, sous-domaines compris (www.claude.ai → Claude)."""

    def __init__(self, services: list[Service]):
        self.by_domain = {d: s for s in services for d in s.domains}

    def match(self, domain: str) -> Service | None:
        labels = domain.lower().strip(".").split(".")
        for i in range(len(labels) - 1):
            service = self.by_domain.get(".".join(labels[i:]))
            if service:
                return service
        return None


def _windns_domain(token: str) -> str:
    """« (7)chatgpt(3)com(0) » → « chatgpt.com »."""
    return ".".join(re.findall(r"\(\d+\)([A-Za-z0-9-]+)", token))


def parse_line(line: str) -> Iterator[Hit]:
    """Un ou plusieurs (domaine, poste) trouvés dans une ligne de journal."""
    squid = _SQUID.match(line)
    if squid:
        client, method, url, ident = squid.groups()
        host = _URL_HOST.match(url)
        if host:
            yield Hit(host.group(1).lower(), client, None if ident == "-" else ident)
        return
    windns = _WINDNS.search(line)
    if windns:
        ip = _IPV4.search(line)
        yield Hit(_windns_domain(windns.group(1)).lower(), ip.group(1) if ip else None)
        return
    ip = _IPV4.search(line)
    seen = set()
    for m in _DOMAIN.finditer(line):
        domain = m.group(1).lower()
        if domain in seen or domain in _NOT_DOMAINS or _IPV4.fullmatch(domain):
            continue
        seen.add(domain)
        yield Hit(domain, ip.group(1) if ip else None)


def _pseudo(value: str | None, key: str) -> str | None:
    if not value:
        return None
    if not key:
        return "poste_" + hashlib.sha256(value.encode()).hexdigest()[:10]
    return "poste_" + hmac.new(key.encode(), value.encode(), hashlib.sha256).hexdigest()[:10]


@dataclass
class _Stats:
    requests: int = 0
    clients: set = field(default_factory=set)
    domains: Counter = field(default_factory=Counter)


def analyze(lines: Iterable[str], services: list[Service] | None = None, key: str = "") -> dict:
    services = services if services is not None else load_catalogue()
    matcher = Matcher(services)
    stats: dict[str, _Stats] = defaultdict(_Stats)
    suspects: Counter = Counter()
    clients_total: set = set()
    lines_read = hits_total = 0
    for line in lines:
        lines_read += 1
        for hit in parse_line(line):
            hits_total += 1
            client = _pseudo(hit.client or hit.user, key)
            service = matcher.match(hit.domain)
            if service is None:
                if _SUSPECT.search(hit.domain):
                    suspects[hit.domain] += 1
                continue
            s = stats[service.id]
            s.requests += 1
            s.domains[hit.domain] += 1
            if client:
                s.clients.add(client)
                clients_total.add(client)
    by_id = {s.id: s for s in services}
    rows = []
    for sid, st in stats.items():
        svc = by_id[sid]
        rows.append({
            "id": sid, "name": svc.name, "vendor": svc.vendor, "category": svc.category, "covered": svc.covered,
            "requests": st.requests, "clients": len(st.clients),
            "domains": [d for d, _ in st.domains.most_common(5)],
        })
    rows.sort(key=lambda r: (r["covered"], -r["clients"], -r["requests"]))
    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "lines_read": lines_read,
        "domains_seen": hits_total,
        "clients_using_ai": len(clients_total),
        "services": rows,
        "uncovered": sum(1 for r in rows if not r["covered"]),
        "to_review": [{"domain": d, "requests": n} for d, n in suspects.most_common(20)],
    }


def _read(paths: list[str]) -> Iterator[str]:
    for p in paths:
        with open(p, encoding="utf-8", errors="replace") as fh:
            yield from fh


def default_output() -> Path:
    explicit = os.getenv("DLP_DISCOVERY_FILE")
    if explicit:
        return Path(explicit)
    events = os.getenv("DLP_EVENTS_FILE")
    return Path(events).with_name("discovery.json") if events else Path("discovery.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dlp_admin.discovery",
                                     description="Repère les outils d'IA dans des journaux réseau.")
    parser.add_argument("logs", nargs="+", help="journaux DNS, proxy ou pare-feu")
    parser.add_argument("--out", help="fichier JSON produit (défaut : à côté du journal d'événements)")
    args = parser.parse_args(argv)
    missing = [p for p in args.logs if not Path(p).is_file()]
    if missing:
        print("Fichier introuvable : " + ", ".join(missing), file=sys.stderr)
        return 1
    report = analyze(_read(args.logs), key=os.getenv("DLP_USER_HASH_KEY", ""))
    report["sources"] = [Path(p).name for p in args.logs]
    out = Path(args.out) if args.out else default_output()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(report['services'])} service(s) d'IA repéré(s), dont {report['uncovered']} non couvert(s) "
          f"par l'extension ; {report['clients_using_ai']} poste(s). Résultat : {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
