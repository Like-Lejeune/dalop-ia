# SPDX-License-Identifier: AGPL-3.0-or-later
import io
import json
import tarfile
from pathlib import Path

import pytest

from dlp_engine.layers.rules import RulesDetector
from dlp_engine.paquets import PaquetError, construire, etat, generer_cles, installer, retour, verifier

BUILTIN = Path(__file__).resolve().parents[1] / "dlp_engine" / "packs"


@pytest.fixture
def editeur(tmp_path):
    prive, public = generer_cles(tmp_path / "cles")
    confiance = tmp_path / "confiance"
    confiance.mkdir()
    (confiance / "psikalab.pub").write_bytes(public.read_bytes())
    return prive, confiance


def packs_v(tmp_path, version: str, extra_rule: bool = False) -> Path:
    """Copie du pack contact, en version donnée (et avec une règle de plus si demandé)."""
    d = tmp_path / f"packs-{version}"
    d.mkdir()
    s = (BUILTIN / "contact.yaml").read_text(encoding="utf-8").replace("version: 1.0.0", f"version: {version}")
    if extra_rule:
        s += """- id: code_interne
  entity_type: CODE_INTERNE
  label: Code interne
  redaction_label: CODE
  pattern: '(?<![A-Z0-9])(?P<value>INT-\\d{4})(?![0-9])'
  score: 0.9
  examples:
    match:
    - text: "voir le code INT-1234"
      value: INT-1234
"""
    (d / "contact.yaml").write_text(s, encoding="utf-8")
    return d


def test_build_verify_install_and_rollback(tmp_path, editeur, monkeypatch):
    prive, confiance = editeur
    monkeypatch.setenv("DLP_CLES_EDITEUR", str(confiance))
    monkeypatch.setenv("DLP_PAQUETS_DIR", str(tmp_path / "installes"))
    monkeypatch.delenv("DLP_RULES_DIR", raising=False)
    v1 = construire("banque-cemac", "2026.12.0", packs_v(tmp_path, "1.1.0"), prive, tmp_path / "v1.dalop")
    v2 = construire("banque-cemac", "2026.12.1", packs_v(tmp_path, "1.2.0", extra_rule=True), prive, tmp_path / "v2.dalop")
    assert verifier(v1)["signataire"] == "psikalab"

    installer(v1)
    assert etat()["actif"] == {"nom": "banque-cemac", "version": "2026.12.0"}
    contact = next(p for p in RulesDetector().packs if p.id == "contact")
    assert contact.version == "1.1.0"  # le paquet remplace le pack intégré de même identifiant

    installer(v2)
    assert [f.text for f in RulesDetector().detect("voir le code INT-1234")] == ["INT-1234"]

    assert retour()["version"] == "2026.12.0"
    assert next(p for p in RulesDetector().packs if p.id == "contact").version == "1.1.0"
    assert RulesDetector().detect("voir le code INT-1234") == []
    with pytest.raises(PaquetError, match="précédente"):
        retour()


def test_tampered_or_unsigned_packages_are_refused(tmp_path, editeur, monkeypatch):
    prive, confiance = editeur
    monkeypatch.setenv("DLP_CLES_EDITEUR", str(confiance))
    ok = construire("p", "1", packs_v(tmp_path, "1.1.0"), prive, tmp_path / "ok.dalop")

    # 1. un fichier modifié après signature
    altere = tmp_path / "altere.dalop"
    with tarfile.open(ok) as src, tarfile.open(altere, "w:gz") as dst:
        for m in src.getmembers():
            data = src.extractfile(m).read()
            if m.name == "packs/contact.yaml":
                data = data.replace(b"score: 0.9", b"score: 0.1")
                m.size = len(data)
            dst.addfile(m, io.BytesIO(data))
    with pytest.raises(PaquetError, match="Empreinte"):
        verifier(altere)

    # 2. signé par une autre clé
    autre, _ = generer_cles(tmp_path / "autre")
    pirate = construire("p", "1", packs_v(tmp_path, "9.9.9"), autre, tmp_path / "pirate.dalop")
    with pytest.raises(PaquetError, match="Signature invalide"):
        verifier(pirate)

    # 3. chemin qui sort du dossier d'installation
    evasion = tmp_path / "evasion.dalop"
    with tarfile.open(ok) as src, tarfile.open(evasion, "w:gz") as dst:
        for m in src.getmembers():
            dst.addfile(m, src.extractfile(m))
        info = tarfile.TarInfo("../../etc/cron.d/x")
        info.size = 1
        dst.addfile(info, io.BytesIO(b"x"))
    with pytest.raises(PaquetError, match="Entrée refusée"):
        verifier(evasion)


def test_pack_with_broken_examples_cannot_be_signed(tmp_path, editeur):
    prive, _ = editeur
    d = packs_v(tmp_path, "1.1.0")
    f = d / "contact.yaml"
    f.write_text(f.read_text(encoding="utf-8").replace("value: a.ngono@", "value: z.zzz@", 1), encoding="utf-8")
    if "z.zzz@" not in f.read_text(encoding="utf-8"):
        pytest.skip("exemple du pack contact différent")
    with pytest.raises(PaquetError):
        construire("p", "1", d, prive, tmp_path / "x.dalop")
