# SPDX-License-Identifier: AGPL-3.0-or-later
"""Profils des sites d'IA : intégrés, validés, remplaçables par un paquet signé."""

import pytest

from dlp_engine import sites_ia
from dlp_engine.paquets import PaquetError, construire, generer_cles, installer


def test_builtin_profiles_cover_the_main_assistants():
    p = sites_ia.charger(dossier_paquet=None)
    for hote in ("chatgpt.com", "chat.openai.com", "claude.ai", "gemini.google.com", "copilot.microsoft.com"):
        assert p["sites"][hote]["editeur"], hote
    assert p["sites"]["chat.openai.com"] == p["sites"]["chatgpt.com"]  # alias
    assert p["source"] == "integre"


@pytest.mark.parametrize("document", [
    {"sites": {"Pas un hôte": {"editeur": ["textarea"]}}},
    {"sites": {"exemple.com": {"editeur": ["textarea{color:red}"]}}},
    {"sites": {"exemple.com": {"editeur": ["<script>"]}}},
    {"sites": {"exemple.com": {"editeur": ["x" * 201]}}},
    {"sites": {"exemple.com": {"editeur": ["a"] * 13}}},
    {"sites": {"exemple.com": {"script": ["alert(1)"]}}},
    {"sites": {"exemple.com": {"meme_que": "absent.com"}}},
    {"pas_de_sites": {}},
])
def test_invalid_profiles_are_refused(document):
    with pytest.raises(sites_ia.ProfilError):
        sites_ia.valider(document)


def test_bundle_profiles_override_site_by_site(tmp_path):
    dossier = tmp_path / "sites"
    dossier.mkdir()
    (dossier / "sites.yaml").write_text(
        'version: "2027.01.05"\nsites:\n  claude.ai:\n    editeur: ["div.nouvel-editeur"]\n    envoi: ["button.nouveau"]\n',
        encoding="utf-8")
    p = sites_ia.charger(dossier_paquet=dossier)
    assert p["source"] == "paquet" and p["version"] == "2027.01.05"
    assert p["sites"]["claude.ai"] == {"editeur": ["div.nouvel-editeur"], "envoi": ["button.nouveau"]}
    assert p["sites"]["chatgpt.com"]["editeur"]  # les autres sites gardent leur profil intégré


def test_broken_bundle_profiles_are_ignored_not_fatal(tmp_path):
    dossier = tmp_path / "sites"
    dossier.mkdir()
    (dossier / "sites.yaml").write_text("sites:\n  claude.ai:\n    editeur: ['a{}']\n", encoding="utf-8")
    p = sites_ia.charger(dossier_paquet=dossier)
    assert p["source"] == "integre" and "ignorés" in p["erreur"]


def test_signed_bundle_can_carry_only_site_profiles(tmp_path, monkeypatch):
    prive, public = generer_cles(tmp_path / "cles")
    confiance = tmp_path / "confiance"
    confiance.mkdir()
    (confiance / "psikalab.pub").write_bytes(public.read_bytes())
    monkeypatch.setenv("DLP_CLES_EDITEUR", str(confiance))
    monkeypatch.setenv("DLP_PAQUETS_DIR", str(tmp_path / "installes"))
    profils = tmp_path / "sites.yaml"
    profils.write_text('version: "2027.01.05"\nsites:\n  claude.ai:\n    editeur: ["div.x"]\n', encoding="utf-8")
    paquet = construire("sites-ia", "2027.01.05", None, prive, tmp_path / "s.dalop", sites=profils)
    installer(paquet)
    p = sites_ia.charger()
    assert p["source"] == "paquet" and p["sites"]["claude.ai"]["editeur"] == ["div.x"]

    mauvais = tmp_path / "mauvais.yaml"
    mauvais.write_text("sites:\n  claude.ai:\n    editeur: ['<x>']\n", encoding="utf-8")
    with pytest.raises(PaquetError):
        construire("sites-ia", "2", None, prive, tmp_path / "m.dalop", sites=mauvais)
