# SPDX-License-Identifier: AGPL-3.0-or-later
"""Mesure de la couche d'IA locale (GLiNER) sur votre machine — kit à lancer une fois.

    python -m ml.mesurer_gliner                       # télécharge le modèle, mesure, écrit le rapport
    python -m ml.mesurer_gliner --model C:\\modeles\\gliner_multi_pii-v1   # modèle déjà téléchargé
    python -m ml.mesurer_gliner --rapide              # 150 textes au lieu de 600 (essai)

Compare, sur le même corpus synthétique camerounais :
  1. les règles seules (ce qui tourne aujourd'hui) ;
  2. règles + GLiNER à plusieurs seuils (la cascade prévue) ;
  3. GLiNER seul, pour voir ce qu'il trouve sans les règles.

Résultat : resultats/mesure-gliner-<date>.md (à renvoyer à PsikaLab) et le détail en JSON.
Aucune donnée réelle n'est utilisée : le corpus est inventé.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from argparse import Namespace
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from ml.eval.benchmark import build_engine, load, run, to_dict  # noqa: E402
from ml.synthetic.generate import generate, split, write_jsonl  # noqa: E402

SEUILS = (0.3, 0.4, 0.5, 0.6)
TYPES_NER = ("PERSON", "ADDRESS", "ORGANIZATION")


def machine() -> dict:
    info = {"systeme": f"{platform.system()} {platform.release()}", "processeur": platform.processor() or platform.machine(),
            "coeurs": os.cpu_count(), "python": platform.python_version()}
    try:
        import onnxruntime
        import gliner
        info["gliner"] = getattr(gliner, "__version__", "?")
        info["onnxruntime"] = onnxruntime.__version__
    except ImportError:
        pass
    try:
        import psutil  # facultatif
        info["memoire_go"] = round(psutil.virtual_memory().total / 1e9, 1)
    except ImportError:
        pass
    return info


def mesurer(nom: str, detector: str, model: str | None, seuil: float, docs: list[dict], data: Path) -> dict:
    print(f"  {nom} …", flush=True)
    debut = time.perf_counter()
    engine = build_engine(detector, model, seuil)
    chargement = time.perf_counter() - debut
    report, latences, chars = run(engine, docs, "overlap")
    args = Namespace(data=data, detector=detector, model=model, threshold=seuil, match="overlap")
    resultat = to_dict(report, latences, chars, args, len(docs))
    resultat["nom"] = nom
    resultat["chargement_s"] = round(chargement, 1)
    return resultat


def ligne(r: dict) -> str:
    m, d, lat = r["micro"], r["document_level"], r["latency_ms"]
    ner = [r["per_type"].get(t) for t in TYPES_NER]
    support = sum(x["support"] for x in r["per_type"].values())
    global_rappel = sum(x["tp"] for x in r["per_type"].values()) / support if support else 0.0
    ner_rappel = " / ".join(f"{x['recall']:.2f}" if x and x["covered"] else "–" for x in ner)
    return (f"| {r['nom']} | {m['precision']:.3f} | {m['recall']:.3f} | {global_rappel:.3f} | {ner_rappel} | "
            f"{d['false_alarm_rate_clean_docs']:.3f} | {lat['p50']} | {lat['p95']} |")


def rapport(resultats: list[dict], infos: dict, n: int) -> str:
    out = [
        f"# Mesure GLiNER — {datetime.now():%Y-%m-%d %H:%M}",
        "",
        f"Corpus synthétique camerounais : {n} textes (correspondance par chevauchement). Machine : "
        + ", ".join(f"{k} {v}" for k, v in infos.items()) + ".",
        "",
        "| Configuration | Précision | Rappel (types couverts) | Rappel (tous types) | Rappel Personne / Adresse / Organisation | Fausses alertes (textes sains) | Latence p50 (ms) | p95 (ms) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
        *[ligne(r) for r in resultats],
        "",
        "Lecture : « tous types » compte aussi ce qu'une configuration ne sait pas chercher (les noms pour les",
        "règles seules). La cascade doit garder la précision des règles et faire monter ce rappel global grâce aux",
        "noms, adresses et organisations. Seuil à retenir : le meilleur compromis sans dépasser ~200 ms au p95.",
        "",
        "Temps de chargement du modèle : " + ", ".join(f"{r['nom']} {r['chargement_s']} s" for r in resultats if "GLiNER" in r["nom"]),
    ]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", default=None, help="nom Hugging Face ou dossier local du modèle GLiNER")
    p.add_argument("--rapide", action="store_true", help="150 textes au lieu de 600")
    p.add_argument("--sortie", type=Path, default=RACINE / "resultats")
    args = p.parse_args(argv)

    try:
        import gliner  # noqa: F401
    except ImportError:
        print("GLiNER n'est pas installé : pip install -e \"engine[ner]\" (ou lancez ml/mesurer-gliner.ps1).")
        return 1

    n = 150 if args.rapide else 600
    data_dir = RACINE / "data" / "mesure-gliner"
    print(f"Corpus synthétique ({n} textes)…")
    data_dir.mkdir(parents=True, exist_ok=True)
    for name, part in split(generate(n * 10, seed=2026)).items():
        write_jsonl(data_dir / f"{name}.jsonl", part)
    data = data_dir / "test.jsonl"
    docs = load(data, n)

    print("Mesures (le premier passage GLiNER télécharge le modèle, ~1 Go) :")
    resultats = [mesurer("Règles seules", "rules", None, 0.5, docs, data)]
    for seuil in SEUILS:
        resultats.append(mesurer(f"Règles + GLiNER (seuil {seuil})", "rules+gliner", args.model, seuil, docs, data))
    resultats.append(mesurer("GLiNER seul (seuil 0.5)", "gliner", args.model, 0.5, docs, data))

    args.sortie.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    infos = machine()
    md = args.sortie / f"mesure-gliner-{stamp}.md"
    md.write_text(rapport(resultats, infos, len(docs)), encoding="utf-8")
    (args.sortie / f"mesure-gliner-{stamp}.json").write_text(
        json.dumps({"machine": infos, "resultats": resultats}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + md.read_text(encoding="utf-8"))
    print(f"Rapport : {md}  (à renvoyer à PsikaLab)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
