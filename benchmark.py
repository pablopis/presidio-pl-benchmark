"""
Benchmark: Vanilla Presidio vs Presidio + Custom Polish Recognizers.
Measures precision, recall, F1 per entity type.

Usage:
    python benchmark.py                    # run both configurations
    python benchmark.py --config vanilla   # vanilla only
    python benchmark.py --config custom    # custom only
"""

import json
import argparse
from collections import defaultdict
from typing import List, Dict, Tuple
from tabulate import tabulate

from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider

from recognizers import (
    PeselRecognizer,
    PolishIbanRecognizer,
    NipRecognizer,
    PolishPhoneRecognizer,
)


# ── ENTITY TYPE MAPPING ──
# Map Presidio's built-in entity names to our ground truth labels
ENTITY_MAP = {
    # Built-in Presidio → our ground truth
    "PERSON": "PERSON",
    "EMAIL_ADDRESS": "EMAIL_ADDRESS",
    "PHONE_NUMBER": "PL_PHONE",
    "IBAN_CODE": "PL_IBAN",
    # Custom recognizers use our labels directly
    "PL_PESEL": "PL_PESEL",
    "PL_IBAN": "PL_IBAN",
    "PL_NIP": "PL_NIP",
    "PL_PHONE": "PL_PHONE",
}

# Reverse map for ground truth → what Presidio might detect as
GT_TO_PRESIDIO = defaultdict(set)
for presidio_type, gt_type in ENTITY_MAP.items():
    GT_TO_PRESIDIO[gt_type].add(presidio_type)


def create_vanilla_analyzer() -> AnalyzerEngine:
    """Create standard Presidio analyzer with default English NLP."""
    return AnalyzerEngine()


def create_custom_analyzer(use_polish_nlp: bool = False) -> AnalyzerEngine:
    """Create Presidio analyzer with custom Polish recognizers."""
    if use_polish_nlp:
        configuration = {
            "nlp_engine_name": "spacy",
            "models": [
                {"lang_code": "pl", "model_name": "pl_core_news_lg"},
                {"lang_code": "en", "model_name": "en_core_web_lg"},
            ],
            "ner_model_configuration": {
                "model_to_presidio_entity_mapping": {
                    "persName": "PERSON",
                    "placeName": "LOCATION",
                    "geogName": "LOCATION",
                    "orgName": "ORGANIZATION",
                }
            },
        }
        provider = NlpEngineProvider(nlp_configuration=configuration)
        nlp_engine = provider.create_engine()
        analyzer = AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=["pl", "en"])

        from presidio_analyzer.predefined_recognizers import SpacyRecognizer
        pl_spacy = SpacyRecognizer(supported_language="pl", supported_entities=["PERSON"])
        analyzer.registry.add_recognizer(pl_spacy)
    else:
        analyzer = AnalyzerEngine()

    # Register custom recognizers
    analyzer.registry.add_recognizer(PeselRecognizer(supported_language="pl"))
    analyzer.registry.add_recognizer(PolishIbanRecognizer(supported_language="pl"))
    analyzer.registry.add_recognizer(NipRecognizer(supported_language="pl"))
    analyzer.registry.add_recognizer(PolishPhoneRecognizer(supported_language="pl"))

    # Also register for English (Presidio default)
    analyzer.registry.add_recognizer(PeselRecognizer(supported_language="en"))
    analyzer.registry.add_recognizer(PolishIbanRecognizer(supported_language="en"))
    analyzer.registry.add_recognizer(NipRecognizer(supported_language="en"))
    analyzer.registry.add_recognizer(PolishPhoneRecognizer(supported_language="en"))

    return analyzer


def run_detection(
    analyzer: AnalyzerEngine,
    text: str,
    language: str = "en",
    score_threshold: float = 0.3,
) -> List[Dict]:
    """Run Presidio on text, return detected entities."""
    results = analyzer.analyze(
        text=text,
        language=language,
        score_threshold=score_threshold,
    )
    detected = []
    for r in results:
        detected.append({
            "type": r.entity_type,
            "start": r.start,
            "end": r.end,
            "score": r.score,
            "value": text[r.start:r.end],
        })
    return detected


def compute_metrics(
    ground_truth: List[Dict],
    detected: List[Dict],
    iou_threshold: float = 0.5,
) -> Dict[str, Dict[str, float]]:
    """
    Compute per-entity-type precision, recall, F1.
    Uses IoU (Intersection over Union) for span matching.
    """
    # Collect all entity types
    all_types = set()
    for ent in ground_truth:
        all_types.add(ent["type"])
    for ent in detected:
        mapped = ENTITY_MAP.get(ent["type"], ent["type"])
        all_types.add(mapped)

    metrics = {}
    for entity_type in all_types:
        gt_spans = [(e["start"], e["end"]) for e in ground_truth if e["type"] == entity_type]

        # Get detected spans that map to this entity type
        possible_types = GT_TO_PRESIDIO.get(entity_type, {entity_type})
        det_spans = [(e["start"], e["end"]) for e in detected if e["type"] in possible_types]

        tp = 0
        matched_gt = set()
        matched_det = set()

        for di, (ds, de) in enumerate(det_spans):
            for gi, (gs, ge) in enumerate(gt_spans):
                if gi in matched_gt:
                    continue
                # Compute IoU
                inter_start = max(ds, gs)
                inter_end = min(de, ge)
                intersection = max(0, inter_end - inter_start)
                union = (de - ds) + (ge - gs) - intersection
                iou = intersection / union if union > 0 else 0

                if iou >= iou_threshold:
                    tp += 1
                    matched_gt.add(gi)
                    matched_det.add(di)
                    break

        fp = len(det_spans) - len(matched_det)
        fn = len(gt_spans) - len(matched_gt)

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

        metrics[entity_type] = {
            "tp": tp, "fp": fp, "fn": fn,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": len(gt_spans),
        }

    return metrics


def run_benchmark(config: str = "both"):
    """Run full benchmark and print results."""
    # Load dataset
    with open("data/pl_pii_dataset.json", "r", encoding="utf-8") as f:
        dataset = json.load(f)

    print(f"Loaded {len(dataset)} samples\n")

    configs = []
    if config in ("vanilla", "both"):
        configs.append(("Vanilla Presidio (en)", create_vanilla_analyzer(), "en"))
    if config in ("custom", "both"):
        try:
            configs.append(("Custom PL Recognizers (pl NLP)", create_custom_analyzer(use_polish_nlp=True), "pl"))
        except Exception:
            print("⚠ Polish spaCy model not found, using English NLP + custom recognizers")
            configs.append(("Custom PL Recognizers (en NLP)", create_custom_analyzer(use_polish_nlp=False), "en"))

    all_results = {}

    for config_name, analyzer, lang in configs:
        print(f"{'═' * 60}")
        print(f"  Running: {config_name}")
        print(f"{'═' * 60}")

        # Aggregate metrics across all samples
        agg_metrics = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "support": 0})

        for record in dataset:
            detected = run_detection(analyzer, record["text"], language=lang)
            sample_metrics = compute_metrics(record["entities"], detected)

            for etype, m in sample_metrics.items():
                agg_metrics[etype]["tp"] += m["tp"]
                agg_metrics[etype]["fp"] += m["fp"]
                agg_metrics[etype]["fn"] += m["fn"]
                agg_metrics[etype]["support"] += m["support"]

        # Compute final precision/recall/F1
        table_rows = []
        total_tp, total_fp, total_fn = 0, 0, 0

        for etype in sorted(agg_metrics.keys()):
            m = agg_metrics[etype]
            tp, fp, fn = m["tp"], m["fp"], m["fn"]
            p = tp / (tp + fp) if (tp + fp) > 0 else 0
            r = tp / (tp + fn) if (tp + fn) > 0 else 0
            f1 = 2 * p * r / (p + r) if (p + r) > 0 else 0

            table_rows.append([etype, m["support"], tp, fp, fn, f"{p:.2%}", f"{r:.2%}", f"{f1:.2%}"])
            total_tp += tp
            total_fp += fp
            total_fn += fn

        # Totals
        total_p = total_tp / (total_tp + total_fp) if (total_tp + total_fp) > 0 else 0
        total_r = total_tp / (total_tp + total_fn) if (total_tp + total_fn) > 0 else 0
        total_f1 = 2 * total_p * total_r / (total_p + total_r) if (total_p + total_r) > 0 else 0
        table_rows.append(["─" * 14, "─" * 3, "─" * 3, "─" * 3, "─" * 3, "─" * 6, "─" * 6, "─" * 6])
        table_rows.append(["TOTAL", total_tp + total_fn, total_tp, total_fp, total_fn,
                           f"{total_p:.2%}", f"{total_r:.2%}", f"{total_f1:.2%}"])

        print(tabulate(table_rows,
                       headers=["Entity", "Support", "TP", "FP", "FN", "Precision", "Recall", "F1"],
                       tablefmt="simple"))
        print()

        all_results[config_name] = {
            "metrics": dict(agg_metrics),
            "total": {"precision": total_p, "recall": total_r, "f1": total_f1},
        }

    # ── COMPARISON TABLE ──
    if len(all_results) == 2:
        print(f"\n{'═' * 60}")
        print(f"  COMPARISON: Vanilla vs Custom")
        print(f"{'═' * 60}")

        names = list(all_results.keys())
        r1, r2 = all_results[names[0]], all_results[names[1]]

        comp_rows = []
        for metric_name in ["precision", "recall", "f1"]:
            v1 = r1["total"][metric_name]
            v2 = r2["total"][metric_name]
            delta = v2 - v1
            arrow = "↑" if delta > 0 else "↓" if delta < 0 else "→"
            comp_rows.append([
                metric_name.upper(),
                f"{v1:.2%}",
                f"{v2:.2%}",
                f"{arrow} {abs(delta):.2%}",
            ])

        print(tabulate(comp_rows,
                       headers=["Metric", names[0], names[1], "Delta"],
                       tablefmt="simple"))

    # Save results
    output_path = "results/benchmark_results.json"
    serializable = {}
    for k, v in all_results.items():
        serializable[k] = {
            "total": v["total"],
            "per_entity": {etype: dict(m) for etype, m in v["metrics"].items()},
        }
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(serializable, f, indent=2)
    print(f"\nResults saved to {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Presidio PL Benchmark")
    parser.add_argument("--config", choices=["vanilla", "custom", "both"], default="both")
    args = parser.parse_args()
    run_benchmark(args.config)
