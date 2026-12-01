# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests des packs de règles.

test_pack_examples vérifie automatiquement les exemples écrits dans chaque pack :
un contributeur qui ajoute une règle et ses exemples sait tout de suite si elle fonctionne.
"""

import textwrap

import pytest

from dlp_engine import Engine
from dlp_engine.layers.rules import BUILTIN_PACKS, PackError, RulesDetector, load_pack, load_packs

CASES = [
    (pack.id, rec, pack.examples[rec.name])
    for pack in BUILTIN_PACKS
    for rec in pack.recognizers
]


def test_builtin_packs_loaded():
    assert {p.id for p in BUILTIN_PACKS} == {
        "cemac-finance", "cameroun-mobile-money", "cameroun-identite", "contact", "secrets-techniques"}
    assert all(p.version and p.name for p in BUILTIN_PACKS)


@pytest.mark.parametrize("pack_id,rec,examples", CASES, ids=[f"{c[0]}/{c[1].name}" for c in CASES])
def test_pack_examples(pack_id, rec, examples):
    matches, no_matches = examples
    assert matches, f"{pack_id}/{rec.name} : ajoutez au moins un exemple « match »"
    detector = RulesDetector([rec])
    for ex in matches:
        found = [f.text for f in detector.detect(ex.text)]
        assert ex.value in found, f"« {ex.text} » devrait détecter « {ex.value} », trouvé {found}"
    for text in no_matches:
        assert detector.detect(text) == [], f"« {text} » ne devrait rien détecter"


def write(tmp_path, name, content):
    path = tmp_path / name
    path.write_text(textwrap.dedent(content), encoding="utf-8")
    return path


MATRICULE_PACK = """
    id: interne-ace
    name: Identifiants internes
    version: 1.0.0
    recognizers:
      - id: matricule_agent
        entity_type: MATRICULE_AGENT
        label: Matricule agent
        redaction_label: MATRICULE
        severity: high
        pattern: '(?<![A-Z0-9])(?P<value>AGT-\\d{5})(?![0-9])'
        score: 0.9
        examples:
          match:
            - text: "L'agent AGT-00412 a validé"
              value: AGT-00412
          no_match:
            - "AGT-12 incomplet"
"""


def test_custom_pack_from_rules_dir(tmp_path):
    write(tmp_path, "interne.yaml", MATRICULE_PACK)
    write(tmp_path, "ignore.txt", "pas un pack")
    detector = RulesDetector(rules_dir=str(tmp_path))
    assert "interne-ace" in {p.id for p in detector.packs}
    result = Engine([detector]).scan("Dossier suivi par AGT-00412, tél 699123456", with_redaction=True)
    found = {f.type: f for f in result.findings}
    assert found["MATRICULE_AGENT"].severity.value == "high"
    assert found["MATRICULE_AGENT"].detail["pack"] == "interne-ace"
    assert result.redaction.text == "Dossier suivi par [MATRICULE_1], tél [TELEPHONE_1]"


def test_rules_dir_from_environment(tmp_path, monkeypatch):
    write(tmp_path, "interne.yaml", MATRICULE_PACK)
    monkeypatch.setenv("DLP_RULES_DIR", str(tmp_path))
    assert "MATRICULE_AGENT" in RulesDetector().supported_types


@pytest.mark.parametrize("bad,message", [
    ("id: vide\nname: X\nversion: 1\nrecognizers: []", "recognizers"),
    (MATRICULE_PACK.replace("(?P<value>AGT", "(AGT"), "(?P<value>"),
    (MATRICULE_PACK.replace("        redaction_label: MATRICULE\n", ""), "redaction_label"),
    (MATRICULE_PACK.replace("validator", "x").replace("score: 0.9", "score: 0.9\n        validator: inconnu"), "validateur inconnu"),
    (MATRICULE_PACK.replace("severity: high", "severity: grave"), "severity"),
    (MATRICULE_PACK.replace("score: 0.9", "score: 0.9\n        couleur: rouge"), "champs inconnus"),
    (MATRICULE_PACK.replace("AGT-\\d{5})", "AGT-\\d{5}"), "motif invalide"),
])
def test_invalid_packs_give_clear_errors(tmp_path, bad, message):
    path = write(tmp_path, "mauvais.yaml", bad)
    with pytest.raises(PackError, match=message.replace("(", r"\(").replace(")", r"\)").replace("?", r"\?")):
        load_pack(path)


def test_duplicate_pack_ids_rejected(tmp_path):
    write(tmp_path, "a.yaml", MATRICULE_PACK)
    write(tmp_path, "b.yaml", MATRICULE_PACK)
    with pytest.raises(PackError, match="défini deux fois"):
        load_packs(include_builtin=False, extra_dir=tmp_path)



def test_custom_pack_examples_checked_at_startup(tmp_path):
    rules = tmp_path / "regles"
    rules.mkdir()
    write(rules, "faux.yaml", MATRICULE_PACK.replace("value: AGT-00412", "value: AGT-99999"))
    with pytest.raises(PackError, match="devrait détecter « AGT-99999 »"):
        RulesDetector(rules_dir=str(rules))


def test_example_pack_shipped_with_deploy_is_valid(tmp_path):
    from pathlib import Path
    example = Path(__file__).resolve().parents[2] / "deploy" / "local" / "regles" / "matricules-internes.yaml.exemple"
    rules = tmp_path / "regles"
    rules.mkdir()
    (rules / "matricules-internes.yaml").write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
    detector = RulesDetector(rules_dir=str(rules))
    found = {f.type: f.text for f in detector.detect("Le dossier client YD20240117 est suivi par AGT-00412")}
    assert found["MATRICULE_AGENT"] == "AGT-00412" and found["DOSSIER_CLIENT"] == "YD20240117"
