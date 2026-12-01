# SPDX-License-Identifier: AGPL-3.0-or-later
"""Banc d'essai : mesure un détecteur sur un corpus annoté.

Exemples (depuis la racine du dépôt) :
    python -m ml.eval.benchmark --data data/synth/test.jsonl --detector rules
    python -m ml.eval.benchmark --data data/synth/test.jsonl --detector gliner --model urchade/gliner_multi_pii-v1
    python -m ml.eval.benchmark --data data/synth/test.jsonl --detector rules+gliner --out results/rules_gliner.json

--detector gliner     : le modèle seul, interrogé sur tous les types (libellés étendus)
--detector rules+gliner : la cascade prévue en production (règles, puis NER sur noms/adresses/organisations)
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from dlp_engine import Engine
from dlp_engine.layers.rules import RulesDetector

from .metrics import Report, Span, accumulate, percentile


def build_engine(detector: str, model: str | None, threshold: float) -> Engine:
    detectors: list = []
    if detector in ("rules", "rules+gliner"):
        detectors.append(RulesDetector())
    if detector in ("gliner", "rules+gliner"):
        from dlp_engine.layers.ner import DEFAULT_LABELS, DEFAULT_MODEL, EXTENDED_LABELS, GlinerDetector

        labels = EXTENDED_LABELS if detector == "gliner" else DEFAULT_LABELS
        detectors.append(GlinerDetector(model_name=model or DEFAULT_MODEL, labels=labels, threshold=threshold))
    if not detectors:
        raise SystemExit(f"détecteur inconnu : {detector}")
    return Engine(detectors)


def load(path: Path, limit: int | None) -> list[dict]:
    docs = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                docs.append(json.loads(line))
            if limit and len(docs) >= limit:
                break
    return docs


def run(engine: Engine, docs: list[dict], mode: str) -> tuple[Report, list[float], int]:
    covered = frozenset().union(*(d.supported_types for d in engine.detectors))
    report = Report(covered_types=covered)
    latencies: list[float] = []
    chars = 0
    for doc in docs:
        started = time.perf_counter()
        result = engine.scan(doc["text"])
        latencies.append((time.perf_counter() - started) * 1000)
        chars += len(doc["text"])
        gold = [Span(s["start"], s["end"], s["type"]) for s in doc["spans"]]
        pred = [Span(f.start, f.end, f.type) for f in result.findings]
        accumulate(report, gold, pred, mode)
    return report, latencies, chars


def to_dict(report: Report, latencies: list[float], chars: int, args: argparse.Namespace, n_docs: int) -> dict:
    per_type = {}
    for t, c in sorted(report.per_type.items(), key=lambda kv: -(kv[1].tp + kv[1].fn)):
        per_type[t] = {
            "covered": t in report.covered_types,
            "support": c.tp + c.fn,
            "tp": c.tp, "fp": c.fp, "fn": c.fn,
            "precision": round(c.precision, 4),
            "recall": round(c.recall, 4),
            "f1": round(c.f1, 4),
        }
    micro = report.micro
    dl = report.doc_level
    return {
        "config": {"data": str(args.data), "detector": args.detector, "model": args.model,
                   "threshold": args.threshold, "match": args.match, "documents": n_docs},
        "micro": {"precision": round(micro.precision, 4), "recall": round(micro.recall, 4), "f1": round(micro.f1, 4)},
        "document_level": {
            "recall_sensitive_docs": round(dl.recall, 4),
            "false_alarm_rate_clean_docs": round(dl.false_alarm_rate, 4),
            **vars(dl),
        },
        "latency_ms": {
            "p50": round(percentile(latencies, 0.5), 2),
            "p95": round(percentile(latencies, 0.95), 2),
            "max": round(max(latencies, default=0.0), 2),
            "per_1000_chars_mean": round(sum(latencies) / chars * 1000, 2) if chars else 0.0,
        },
        "per_type": per_type,
    }


def to_markdown(data: dict) -> str:
    cfg, micro, dl, lat = data["config"], data["micro"], data["document_level"], data["latency_ms"]
    lines = [
        f"## Banc d'essai — détecteur `{cfg['detector']}` ({cfg['documents']} textes, correspondance {cfg['match']})",
        "",
        f"Micro-moyenne (types couverts) : précision {micro['precision']:.3f} · rappel {micro['recall']:.3f} · F1 {micro['f1']:.3f}",
        f"Niveau document : rappel {dl['recall_sensitive_docs']:.3f} · fausses alertes {dl['false_alarm_rate_clean_docs']:.3f}",
        f"Latence : p50 {lat['p50']} ms · p95 {lat['p95']} ms · max {lat['max']} ms",
        "",
        "| Type | Couvert | Support | Précision | Rappel | F1 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for t, m in data["per_type"].items():
        if m["covered"]:
            lines.append(f"| {t} | oui | {m['support']} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} |")
        else:
            lines.append(f"| {t} | non | {m['support']} | – | – | – |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--detector", choices=["rules", "gliner", "rules+gliner"], default="rules")
    parser.add_argument("--model", default=None, help="modèle GLiNER (Hugging Face)")
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--match", choices=["exact", "overlap"], default="exact")
    parser.add_argument("--limit", type=int, default=None, help="nombre max de textes")
    parser.add_argument("--out", type=Path, default=None, help="fichier JSON de résultats")
    args = parser.parse_args(argv)

    docs = load(args.data, args.limit)
    engine = build_engine(args.detector, args.model, args.threshold)
    report, latencies, chars = run(engine, docs, args.match)
    data = to_dict(report, latencies, chars, args, len(docs))
    print(to_markdown(data))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nRésultats écrits dans {args.out}")


if __name__ == "__main__":
    main()
