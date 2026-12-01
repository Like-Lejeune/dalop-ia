# SPDX-License-Identifier: AGPL-3.0-or-later
"""Chargement des packs de règles (fichiers YAML).

Un pack regroupe des reconnaisseurs pour un domaine (finance CEMAC, identité camerounaise,
secrets techniques...). Les packs sont de simples fichiers texte : n'importe qui peut les lire,
les corriger ou en proposer de nouveaux, sans toucher au code Python.

Packs intégrés : dlp_engine/packs/*.yaml
Packs propres à une organisation (matricules internes, numéros clients...) : tout fichier
*.yaml du dossier indiqué par la variable d'environnement DLP_RULES_DIR.

Format : voir dlp_engine/packs/README.md.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from ...models import REDACTION_LABELS, Severity, register_type
from .recognizers import Recognizer
from .validators import DETAILS, VALIDATORS

BUILTIN_DIR = Path(__file__).resolve().parents[2] / "packs"
_TYPE_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,39}$")
_REDACTION_RE = re.compile(r"^[A-Z]{2,20}$")
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,59}$")
_RECOGNIZER_KEYS = {"id", "entity_type", "label", "pattern", "ignore_case", "score", "validator", "shrink_on_fail",
                    "detail", "kind", "context", "severity", "redaction_label", "examples"}
_CONTEXT_KEYS = {"positive", "negative", "required", "window", "boost", "penalty"}
# Types fournis par le moteur : ils ont déjà un libellé de masquage. Figé au démarrage, pour qu'un
# type déclaré par un pack ne dispense pas un autre pack de déclarer le sien.
_BUILTIN_TYPES = frozenset(REDACTION_LABELS)


class PackError(ValueError):
    """Pack de règles invalide : le message indique le fichier et le champ fautif."""


@dataclass(frozen=True)
class Example:
    text: str
    value: str


@dataclass(frozen=True)
class Pack:
    id: str
    name: str
    version: str
    description: str
    source: Path
    recognizers: tuple[Recognizer, ...]
    examples: dict[str, tuple[tuple[Example, ...], tuple[str, ...]]] = field(default_factory=dict)

    @property
    def types(self) -> list[str]:
        return sorted({r.entity_type for r in self.recognizers})


def _fail(path: Path, where: str, message: str) -> PackError:
    return PackError(f"{path.name} — {where} : {message}")


def _parse_recognizer(path: Path, pack_id: str, raw: Any, index: int) -> tuple[Recognizer, tuple, tuple]:
    where = f"reconnaisseur n° {index + 1}"
    if not isinstance(raw, dict):
        raise _fail(path, where, "doit être un objet")
    rid = raw.get("id")
    if isinstance(rid, str):
        where = f"reconnaisseur « {rid} »"
    unknown = set(raw) - _RECOGNIZER_KEYS
    if unknown:
        raise _fail(path, where, f"champs inconnus {sorted(unknown)}")
    for key in ("id", "entity_type", "label", "pattern"):
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            raise _fail(path, where, f"champ « {key} » obligatoire (texte)")
    if not _ID_RE.match(rid):
        raise _fail(path, where, "« id » : minuscules, chiffres, - et _ uniquement")
    entity_type = raw["entity_type"]
    if not _TYPE_RE.match(entity_type):
        raise _fail(path, where, "« entity_type » : MAJUSCULES, chiffres et _ (ex. MATRICULE_AGENT)")

    flags = re.IGNORECASE if raw.get("ignore_case") else 0
    try:
        pattern = re.compile(raw["pattern"], flags)
    except re.error as exc:
        raise _fail(path, where, f"motif invalide : {exc}") from None
    if "value" not in pattern.groupindex:
        raise _fail(path, where, "le motif doit contenir un groupe nommé (?P<value>...)")

    score = raw.get("score", 0.8)
    if not isinstance(score, (int, float)) or not 0 < score <= 1:
        raise _fail(path, where, "« score » doit être compris entre 0 et 1")

    validator = None
    if raw.get("validator") is not None:
        validator = VALIDATORS.get(raw["validator"])
        if validator is None:
            raise _fail(path, where, f"validateur inconnu « {raw['validator']} » (disponibles : {sorted(VALIDATORS)})")
    detail = None
    if raw.get("detail") is not None:
        detail = DETAILS.get(raw["detail"])
        if detail is None:
            raise _fail(path, where, f"détail inconnu « {raw['detail']} » (disponibles : {sorted(DETAILS)})")

    severity = None
    if raw.get("severity") is not None:
        try:
            severity = Severity(raw["severity"])
        except ValueError:
            raise _fail(path, where, "« severity » : critical, high, medium ou low") from None

    redaction_label = raw.get("redaction_label")
    if redaction_label is not None and not _REDACTION_RE.match(str(redaction_label)):
        raise _fail(path, where, "« redaction_label » : 2 à 20 lettres MAJUSCULES sans accent (ex. MATRICULE)")
    if entity_type not in _BUILTIN_TYPES and redaction_label is None:
        # Un nouveau type doit dire comment il apparaîtra une fois masqué : [MATRICULE_1]...
        raise _fail(path, where, "nouveau type : ajouter « redaction_label » (ex. MATRICULE)")

    ctx = raw.get("context") or {}
    if not isinstance(ctx, dict) or set(ctx) - _CONTEXT_KEYS:
        raise _fail(path, where, f"« context » : champs autorisés {sorted(_CONTEXT_KEYS)}")

    register_type(entity_type, label=raw["label"], severity=severity, redaction_label=redaction_label)

    recognizer = Recognizer(
        name=rid,
        entity_type=entity_type,
        pattern=pattern,
        base_score=float(score),
        validator=validator,
        shrink_on_fail=bool(raw.get("shrink_on_fail", False)),
        positive_context=tuple(ctx.get("positive") or ()),
        negative_context=tuple(ctx.get("negative") or ()),
        require_context=bool(ctx.get("required", False)),
        context_window=int(ctx.get("window", 40)),
        context_boost=float(ctx.get("boost", 0.15)),
        context_penalty=float(ctx.get("penalty", 0.4)),
        detail=detail,
        tags=(raw["kind"],) if raw.get("kind") else (),
        label=raw["label"],
        severity=severity,
        pack=pack_id,
    )

    examples = raw.get("examples") or {}
    if not isinstance(examples, dict) or set(examples) - {"match", "no_match"}:
        raise _fail(path, where, "« examples » : champs autorisés ['match', 'no_match']")
    match_list = examples.get("match") or []
    if not isinstance(match_list, list) or not all(
            isinstance(e, dict) and isinstance(e.get("text"), str) and isinstance(e.get("value"), str)
            for e in match_list):
        raise _fail(path, where, "« examples.match » : liste de {text: ..., value: ...}")
    matches = tuple(Example(text=e["text"], value=e["value"]) for e in match_list)
    no_matches = tuple(str(t) for t in examples.get("no_match") or [])
    return recognizer, matches, no_matches


def load_pack(path: str | os.PathLike[str]) -> Pack:
    path = Path(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise PackError(f"{path.name} — YAML illisible : {exc}") from None
    if not isinstance(data, dict):
        raise _fail(path, "fichier", "doit contenir un objet (id, name, recognizers...)")
    for key in ("id", "name", "version"):
        if not isinstance(data.get(key), (str, int, float)) or not str(data[key]).strip():
            raise _fail(path, "en-tête", f"champ « {key} » obligatoire")
    if not _ID_RE.match(str(data["id"])):
        raise _fail(path, "en-tête", "« id » : minuscules, chiffres, - et _ uniquement")
    raws = data.get("recognizers")
    if not isinstance(raws, list) or not raws:
        raise _fail(path, "en-tête", "« recognizers » : liste non vide obligatoire")

    recognizers, examples = [], {}
    for i, raw in enumerate(raws):
        rec, matches, no_matches = _parse_recognizer(path, str(data["id"]), raw, i)
        recognizers.append(rec)
        examples[rec.name] = (matches, no_matches)
    return Pack(id=str(data["id"]), name=str(data["name"]), version=str(data["version"]),
                description=str(data.get("description", "")).strip(), source=path,
                recognizers=tuple(recognizers), examples=examples)


def _yaml_files(folder: str | os.PathLike[str] | None) -> list[Path]:
    if not folder or not Path(folder).is_dir():
        return []
    return sorted(Path(folder).glob("*.yaml")) + sorted(Path(folder).glob("*.yml"))


def load_packs(include_builtin: bool = True, extra_dir: str | os.PathLike[str] | None = None,
               bundle_dir: str | os.PathLike[str] | None = None) -> list[Pack]:
    """Charge, dans l'ordre : les packs intégrés, ceux du paquet signé actif (`bundle_dir`, qui
    remplacent les packs intégrés de même identifiant : versions plus récentes publiées par
    PsikaLab), puis ceux de l'organisation (`extra_dir`, ex. matricules internes)."""
    bundle = [load_pack(f) for f in _yaml_files(bundle_dir)]
    replaced = {p.id for p in bundle}
    builtin = [load_pack(f) for f in sorted(BUILTIN_DIR.glob("*.yaml"))] if include_builtin else []
    packs = [p for p in builtin if p.id not in replaced] + bundle + [load_pack(f) for f in _yaml_files(extra_dir)]
    seen: dict[str, Path] = {}
    names: dict[str, str] = {}
    for pack in packs:
        if pack.id in seen:
            raise PackError(f"pack « {pack.id} » défini deux fois : {seen[pack.id].name} et {pack.source.name}")
        seen[pack.id] = pack.source
        for rec in pack.recognizers:
            if rec.name in names:
                raise PackError(f"reconnaisseur « {rec.name} » défini dans {names[rec.name]} et {pack.id}")
            names[rec.name] = pack.id
    return packs


def recognizers_of(packs: list[Pack]) -> tuple[Recognizer, ...]:
    return tuple(r for p in packs for r in p.recognizers)


def env_rules_dir() -> str | None:
    value = os.getenv("DLP_RULES_DIR", "").strip()
    return value or None


def active_bundle_dir(kind: str = "packs") -> Path | None:
    """Dossier `kind` (packs, modeles/...) du paquet signé actif, d'après DLP_PAQUETS_DIR/actif.json."""
    root = os.getenv("DLP_PAQUETS_DIR", "").strip()
    if not root:
        return None
    actif = Path(root) / "actif.json"
    try:
        import json
        info = json.loads(actif.read_text(encoding="utf-8"))
        folder = Path(root) / "versions" / info["nom"] / info["version"] / kind
    except (OSError, ValueError, KeyError):
        return None
    return folder if folder.is_dir() else None
