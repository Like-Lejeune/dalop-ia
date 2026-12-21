# SPDX-License-Identifier: AGPL-3.0-or-later
"""Paquets de modèles signés : « on entraîne chez PsikaLab, on exécute chez le client ».

Un paquet (.dalop) contient des packs de règles et, s'il y a lieu, un modèle d'IA locale
(GLiNER), avec leurs empreintes et les mesures de la version. PsikaLab le signe ; le client le
vérifie avec la clé publique de l'éditeur avant de l'installer. Aucune donnée ne remonte vers
PsikaLab : le paquet descend, c'est tout.

    python -m dlp_engine.paquets cles DOSSIER                      paire de clés de l'éditeur (une fois)
    python -m dlp_engine.paquets construire --nom banque-cemac --version 2026.12.0 \\
           [--packs DOSSIER] [--modele DOSSIER] [--sites sites.yaml] [--mesures FICHIER.json]
           --cle editeur.key --sortie X.dalop
    python -m dlp_engine.paquets verifier X.dalop                  signature, empreintes, packs
    python -m dlp_engine.paquets installer X.dalop                 vérifie, installe, active
    python -m dlp_engine.paquets retour                            revient à la version précédente
    python -m dlp_engine.paquets etat                              version active et versions installées

Côté client : DLP_PAQUETS_DIR (dossier d'installation) et DLP_CLES_EDITEUR (dossier des clés
publiques de confiance, *.pub). Le moteur charge les packs du paquet actif au démarrage ; ils
remplacent les packs intégrés de même identifiant.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

FORMAT = 1
GARDER = 3          # versions gardées par paquet (pour revenir en arrière)
TAILLE_MAX = 4 * 1024**3


class PaquetError(Exception):
    """Paquet refusé : la raison est lisible telle quelle par un administrateur."""


# --------------------------------------------------------------------------- clés
def generer_cles(dossier: Path) -> tuple[Path, Path]:
    dossier.mkdir(parents=True, exist_ok=True)
    prive, public = dossier / "editeur.key", dossier / "editeur.pub"
    if prive.exists():
        raise PaquetError(f"{prive} existe déjà : on ne l'écrase pas.")
    cle = Ed25519PrivateKey.generate()
    prive.write_bytes(cle.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()))
    os.chmod(prive, 0o600)
    public.write_bytes(cle.public_key().public_bytes(serialization.Encoding.PEM,
                                                     serialization.PublicFormat.SubjectPublicKeyInfo))
    return prive, public


def _cle_privee(path: Path) -> Ed25519PrivateKey:
    cle = serialization.load_pem_private_key(path.read_bytes(), password=None)
    if not isinstance(cle, Ed25519PrivateKey):
        raise PaquetError("La clé de signature doit être une clé Ed25519.")
    return cle


def _cles_publiques(dossier: Path | None) -> list[tuple[str, Ed25519PublicKey]]:
    dossier = dossier or (Path(os.environ["DLP_CLES_EDITEUR"]) if os.getenv("DLP_CLES_EDITEUR") else None)
    if not dossier or not dossier.is_dir():
        raise PaquetError("Aucune clé d'éditeur de confiance : définissez DLP_CLES_EDITEUR (dossier de fichiers .pub).")
    cles = []
    for f in sorted(dossier.glob("*.pub")):
        cle = serialization.load_pem_public_key(f.read_bytes())
        if isinstance(cle, Ed25519PublicKey):
            cles.append((f.stem, cle))
    if not cles:
        raise PaquetError(f"Aucune clé publique Ed25519 dans {dossier}.")
    return cles


# --------------------------------------------------------------------------- construction
def _empreinte(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def construire(nom: str, version: str, packs: Path | None, cle: Path, sortie: Path,
               modele: Path | None = None, mesures: Path | None = None, editeur: str = "PsikaLab",
               sites: Path | None = None) -> Path:
    from .layers.rules.detector import RulesDetector, check_examples
    from .layers.rules.packs import load_packs

    fichiers: dict[str, bytes] = {}
    for f in sorted(packs.glob("*.yaml")) if packs else []:
        fichiers[f"packs/{f.name}"] = f.read_bytes()
    if modele:
        for f in sorted(p for p in modele.rglob("*") if p.is_file()):
            fichiers[f"modeles/gliner/{f.relative_to(modele).as_posix()}"] = f.read_bytes()
    if sites:
        # Profils des sites d'IA pour l'extension : refusés à la construction s'ils sont invalides.
        from .sites_ia import ProfilError, valider
        import yaml
        try:
            valider(yaml.safe_load(sites.read_text(encoding="utf-8")) or {})
        except (ProfilError, yaml.YAMLError) as exc:
            raise PaquetError(f"Profils de sites invalides : {exc}") from exc
        fichiers["sites/sites.yaml"] = sites.read_bytes()
    if not fichiers:
        raise PaquetError("Paquet vide : ni pack, ni modèle, ni profils de sites.")
    # Les packs doivent se charger et tenir leurs exemples avant d'être signés.
    if any(k.startswith("packs/") for k in fichiers):
        for pack in load_packs(include_builtin=False, bundle_dir=packs):
            erreurs = check_examples(pack)
            if erreurs:
                raise PaquetError(f"{pack.id} : " + "; ".join(erreurs))
        RulesDetector(bundle_dir=str(packs), rules_dir="/nonexistent")
    manifeste = {
        "format": FORMAT, "nom": nom, "version": version, "editeur": editeur,
        "cree_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fichiers": {k: _empreinte(v) for k, v in sorted(fichiers.items())},
        "mesures": json.loads(mesures.read_text(encoding="utf-8")) if mesures else None,
    }
    donnees = json.dumps(manifeste, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
    signature = base64.b64encode(_cle_privee(cle).sign(donnees))
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(sortie, "w:gz") as tar:
        for nom_f, contenu in [("paquet.json", donnees), ("paquet.sig", signature), *sorted(fichiers.items())]:
            info = tarfile.TarInfo(nom_f)
            info.size, info.mtime, info.mode = len(contenu), 0, 0o644
            tar.addfile(info, io.BytesIO(contenu))
    return sortie


# --------------------------------------------------------------------------- vérification
def _membres_surs(tar: tarfile.TarFile) -> list[tarfile.TarInfo]:
    """Refuse tout ce qui pourrait écrire hors du dossier d'installation (liens, « .. », chemins absolus)."""
    membres, total = [], 0
    for m in tar.getmembers():
        p = PurePosixPath(m.name)
        if not m.isfile() or p.is_absolute() or ".." in p.parts or m.name.startswith("/"):
            raise PaquetError(f"Entrée refusée dans le paquet : {m.name}")
        total += m.size
        if total > TAILLE_MAX:
            raise PaquetError("Paquet trop volumineux.")
        membres.append(m)
    return membres


def verifier(chemin: Path, cles: Path | None = None) -> dict:
    """Vérifie signature et empreintes ; renvoie le manifeste. Lève PaquetError sinon."""
    try:
        tar = tarfile.open(chemin, "r:gz")
    except (OSError, tarfile.TarError) as exc:
        raise PaquetError(f"Fichier illisible : {exc}") from exc
    with tar:
        membres = {m.name: m for m in _membres_surs(tar)}
        if "paquet.json" not in membres or "paquet.sig" not in membres:
            raise PaquetError("Ce fichier n'est pas un paquet DaLoP IA (paquet.json / paquet.sig absents).")
        donnees = tar.extractfile(membres["paquet.json"]).read()
        signature = base64.b64decode(tar.extractfile(membres["paquet.sig"]).read())
        signataire = None
        for nom, cle in _cles_publiques(cles):
            try:
                cle.verify(signature, donnees)
                signataire = nom
                break
            except InvalidSignature:
                continue
        if signataire is None:
            raise PaquetError("Signature invalide : paquet modifié ou éditeur non reconnu. Installation refusée.")
        manifeste = json.loads(donnees)
        if manifeste.get("format") != FORMAT:
            raise PaquetError(f"Format de paquet non pris en charge : {manifeste.get('format')}")
        attendus = manifeste["fichiers"]
        presents = set(membres) - {"paquet.json", "paquet.sig"}
        if presents != set(attendus):
            raise PaquetError("Le contenu ne correspond pas au manifeste signé (fichiers ajoutés ou retirés).")
        for nom_f, h in attendus.items():
            if _empreinte(tar.extractfile(membres[nom_f]).read()) != h:
                raise PaquetError(f"Empreinte incorrecte : {nom_f}")
    manifeste["signataire"] = signataire
    return manifeste


# --------------------------------------------------------------------------- installation
def _racine(dossier: Path | None) -> Path:
    racine = dossier or (Path(os.environ["DLP_PAQUETS_DIR"]) if os.getenv("DLP_PAQUETS_DIR") else None)
    if racine is None:
        raise PaquetError("Définissez DLP_PAQUETS_DIR (dossier d'installation des paquets).")
    racine.mkdir(parents=True, exist_ok=True)
    return racine


def _historique(racine: Path) -> list[dict]:
    f = racine / "historique.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def _activer(racine: Path, nom: str, version: str) -> None:
    tmp = racine / "actif.json.tmp"
    tmp.write_text(json.dumps({"nom": nom, "version": version}, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, racine / "actif.json")   # bascule atomique


def installer(chemin: Path, dossier: Path | None = None, cles: Path | None = None) -> dict:
    from .layers.rules.detector import RulesDetector

    manifeste = verifier(chemin, cles)
    racine = _racine(dossier)
    cible = racine / "versions" / manifeste["nom"] / manifeste["version"]
    with tempfile.TemporaryDirectory(dir=racine) as tmp:
        with tarfile.open(chemin, "r:gz") as tar:
            for m in _membres_surs(tar):
                dest = Path(tmp) / m.name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(tar.extractfile(m).read())
        # Le moteur doit démarrer avec ces packs (exemples compris) avant qu'on bascule dessus.
        if (Path(tmp) / "packs").is_dir():
            RulesDetector(bundle_dir=str(Path(tmp) / "packs"))
        if (Path(tmp) / "sites" / "sites.yaml").is_file():
            from .sites_ia import ProfilError, _lire
            try:
                _lire(Path(tmp) / "sites" / "sites.yaml")
            except (ProfilError, ValueError) as exc:
                raise PaquetError(f"Profils de sites invalides : {exc}") from exc
        if cible.exists():
            shutil.rmtree(cible)
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(tmp, cible)
        Path(tmp).mkdir()  # TemporaryDirectory veut le supprimer lui-même
    historique = [h for h in _historique(racine) if (h["nom"], h["version"]) != (manifeste["nom"], manifeste["version"])]
    historique.append({"nom": manifeste["nom"], "version": manifeste["version"], "signataire": manifeste["signataire"],
                       "installe_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    (racine / "historique.json").write_text(json.dumps(historique, ensure_ascii=False, indent=2), encoding="utf-8")
    _activer(racine, manifeste["nom"], manifeste["version"])
    # Ménage : garder les GARDER dernières versions de ce paquet.
    du_paquet = [h for h in historique if h["nom"] == manifeste["nom"]]
    for vieux in du_paquet[:-GARDER]:
        shutil.rmtree(racine / "versions" / vieux["nom"] / vieux["version"], ignore_errors=True)
    return manifeste


def retour(dossier: Path | None = None) -> dict:
    racine = _racine(dossier)
    actif = json.loads((racine / "actif.json").read_text(encoding="utf-8"))
    candidats = [h for h in _historique(racine) if h["nom"] == actif["nom"]
                 and (racine / "versions" / h["nom"] / h["version"]).is_dir()]
    versions = [h["version"] for h in candidats]
    if actif["version"] not in versions or versions.index(actif["version"]) == 0:
        raise PaquetError("Aucune version précédente installée.")
    precedente = versions[versions.index(actif["version"]) - 1]
    _activer(racine, actif["nom"], precedente)
    return {"nom": actif["nom"], "version": precedente, "remplace": actif["version"]}


def etat(dossier: Path | None = None) -> dict:
    racine = _racine(dossier)
    f = racine / "actif.json"
    return {"actif": json.loads(f.read_text(encoding="utf-8")) if f.exists() else None,
            "installes": [h for h in _historique(racine) if (racine / "versions" / h["nom"] / h["version"]).is_dir()]}


# --------------------------------------------------------------------------- ligne de commande
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m dlp_engine.paquets", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("cles"); s.add_argument("dossier", type=Path)
    s = sub.add_parser("construire")
    s.add_argument("--nom", required=True); s.add_argument("--version", required=True)
    s.add_argument("--packs", type=Path); s.add_argument("--modele", type=Path)
    s.add_argument("--sites", type=Path, help="profils des sites d'IA (sites.yaml) pour l'extension")
    s.add_argument("--mesures", type=Path); s.add_argument("--cle", type=Path, required=True)
    s.add_argument("--sortie", type=Path, required=True)
    for nom in ("verifier", "installer"):
        s = sub.add_parser(nom); s.add_argument("paquet", type=Path); s.add_argument("--cles", type=Path)
    sub.add_parser("retour"); sub.add_parser("etat")
    a = p.parse_args(argv)
    try:
        if a.cmd == "cles":
            prive, public = generer_cles(a.dossier)
            print(f"Clé privée : {prive} (à garder secrète, hors du dépôt)\nClé publique : {public} (à livrer aux clients)")
        elif a.cmd == "construire":
            out = construire(a.nom, a.version, a.packs, a.cle, a.sortie, a.modele, a.mesures, sites=a.sites)
            print(f"Paquet signé : {out}")
        elif a.cmd == "verifier":
            m = verifier(a.paquet, a.cles)
            print(f"Paquet valide : {m['nom']} {m['version']}, signé par « {m['signataire']} », {len(m['fichiers'])} fichier(s).")
        elif a.cmd == "installer":
            m = installer(a.paquet, cles=a.cles)
            print(f"Installé et actif : {m['nom']} {m['version']}. Redémarrez la passerelle pour l'utiliser.")
        elif a.cmd == "retour":
            r = retour()
            print(f"Retour à {r['nom']} {r['version']} (au lieu de {r['remplace']}). Redémarrez la passerelle.")
        else:
            print(json.dumps(etat(), ensure_ascii=False, indent=2))
    except PaquetError as exc:
        print(f"Refusé : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
