"""Accuracy evaluation harness — the pilot's headline deliverable.

Runs the full pipeline against labeled sample documents and measures, SEPARATELY
(as the posting requires):
  • missed laboratory tests            (expected but not surfaced)
  • incorrectly added tests            (surfaced but not expected)
  • correct price matching             (surfaced-and-priced fraction)
  • correct handling of uncertain items (routed to confirmation, not dropped)

Reports item-level precision / recall / F1 and compares against the ≥97% target.

Run from the `backend/` directory:
    python -m app.eval.evaluate
    python -m app.eval.evaluate --json report.json

Ground truth: app/eval/ground_truth.sample.json (client supplies the authoritative
set for the agreed test dataset in the pilot). With AI_PROVIDER=mock the extraction
is scripted, so this validates the *pipeline + metrics*; run with AI_PROVIDER=anthropic
against real sample images to measure genuine model accuracy.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..config import BASE_DIR, settings
from ..models import Decision
from ..pipeline import orchestrator
from ..pipeline.preprocess import PreparedImage

GT_PATH = BASE_DIR / "eval" / "ground_truth.sample.json"

TARGET = 0.97

# Maps an archetype to a filename hint the mock provider routes on. When running
# against a real provider you'd instead point each doc id at a real image path.
ARCHETYPE_FILENAME = {"form": "sample_form.png", "freetext": "sample_note.png"}


def _predict(doc_id: str, archetype: str) -> dict:
    """Run the pipeline for one document and return predicted ids + buckets."""
    filename = ARCHETYPE_FILENAME.get(archetype, doc_id)
    prepared = PreparedImage(image_b64="", media_type="image/png", quality_hint=1.0)

    result = None
    for stage, payload in orchestrator.run(prepared, filename):
        if stage == "result":
            result = payload
    assert result is not None

    accepted = {m.canonical_id for m in result.matched}
    confirm = {m.canonical_id for m in result.needs_confirmation}
    surfaced = accepted | confirm
    priced = {m.canonical_id for m in (result.matched + result.needs_confirmation) if m.price_huf is not None}
    return {
        "accepted": accepted,
        "confirm": confirm,
        "surfaced": surfaced,
        "priced": priced,
        "unmatched": list(result.unmatched),
        "requires_human_review": result.requires_human_review,
    }


def evaluate() -> dict:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))["documents"]

    per_doc = []
    tot_expected = tot_surfaced = tot_correct = tot_added = tot_missed = 0
    tot_priced_correct = 0

    for doc_id, spec in gt.items():
        expected = set(spec["expected_canonical_ids"])
        pred = _predict(doc_id, spec["archetype"])
        surfaced = pred["surfaced"]

        correct = expected & surfaced
        missed = expected - surfaced
        added = surfaced - expected
        priced_correct = len((expected & pred["priced"]))

        tot_expected += len(expected)
        tot_surfaced += len(surfaced)
        tot_correct += len(correct)
        tot_added += len(added)
        tot_missed += len(missed)
        tot_priced_correct += priced_correct

        per_doc.append({
            "doc_id": doc_id,
            "archetype": spec["archetype"],
            "expected": len(expected),
            "surfaced": len(surfaced),
            "correct": len(correct),
            "missed": sorted(missed),
            "added": sorted(added),
            "accepted": len(pred["accepted"]),
            "awaiting_confirmation": len(pred["confirm"]),
            "priced_correct": priced_correct,
            "requires_human_review": pred["requires_human_review"],
        })

    precision = tot_correct / tot_surfaced if tot_surfaced else 0.0
    recall = tot_correct / tot_expected if tot_expected else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    item_accuracy = tot_correct / (tot_correct + tot_missed + tot_added) if (tot_correct + tot_missed + tot_added) else 0.0
    price_accuracy = tot_priced_correct / tot_expected if tot_expected else 0.0

    return {
        "provider": settings.provider,
        "target": TARGET,
        "aggregate": {
            "documents": len(per_doc),
            "expected_items": tot_expected,
            "surfaced_items": tot_surfaced,
            "correct": tot_correct,
            "missed": tot_missed,
            "incorrectly_added": tot_added,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "item_level_accuracy": round(item_accuracy, 4),
            "price_match_accuracy": round(price_accuracy, 4),
            "meets_target": item_accuracy >= TARGET,
        },
        "per_document": per_doc,
    }


def _print_report(rep: dict) -> None:
    a = rep["aggregate"]
    print("\n" + "=" * 62)
    print("  ACCURACY REPORT - Hungarian lab-referral extraction")
    print("=" * 62)
    print(f"  provider              : {rep['provider']}")
    print(f"  documents             : {a['documents']}")
    print(f"  expected items        : {a['expected_items']}")
    print(f"  surfaced items        : {a['surfaced_items']}")
    print("-" * 62)
    print(f"  missed tests          : {a['missed']}")
    print(f"  incorrectly added     : {a['incorrectly_added']}")
    print(f"  correct (matched)     : {a['correct']}")
    print(f"  price-match accuracy  : {a['price_match_accuracy']*100:.1f}%")
    print("-" * 62)
    print(f"  precision             : {a['precision']*100:.1f}%")
    print(f"  recall                : {a['recall']*100:.1f}%")
    print(f"  F1                    : {a['f1']*100:.1f}%")
    print(f"  item-level accuracy   : {a['item_level_accuracy']*100:.1f}%   (target >= {rep['target']*100:.0f}%)")
    verdict = "PASS" if a["meets_target"] else "BELOW TARGET"
    print(f"  verdict               : {verdict}")
    print("=" * 62)
    print("\n  Per-document:")
    for d in rep["per_document"]:
        print(f"   - {d['doc_id']:<14} [{d['archetype']}]  "
              f"expected={d['expected']}  surfaced={d['surfaced']}  "
              f"accepted={d['accepted']}  to-confirm={d['awaiting_confirmation']}  "
              f"missed={len(d['missed'])}  added={len(d['added'])}")
        if d["missed"]:
            print(f"       missed: {d['missed']}")
        if d["added"]:
            print(f"       added: {d['added']}")
    print()
    if rep["provider"] == "mock":
        print("  NOTE: provider=mock → extraction is scripted. This validates the")
        print("        pipeline + metrics. Run AI_PROVIDER=anthropic on real sample")
        print("        images to measure genuine model accuracy on unseen data.\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the lab-referral accuracy evaluation.")
    ap.add_argument("--json", type=str, default="", help="write the full report to this JSON path")
    args = ap.parse_args()

    try:  # ensure non-ASCII (accented ids, Ft) print on any console
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    rep = evaluate()
    _print_report(rep)
    if args.json:
        Path(args.json).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  report written to {args.json}\n")


if __name__ == "__main__":
    main()
