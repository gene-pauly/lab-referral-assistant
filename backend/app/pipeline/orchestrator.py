"""Pipeline orchestrator — runs the stages and emits live status events.

Yields (stage, human_message) tuples for the SSE status stream, then a final
("result", AssistantResult) tuple. This is the backbone the widget's progress
indicator subscribes to.
"""
from __future__ import annotations

from typing import Iterator

from ..config import settings
from ..knowledge.catalog import get_catalog, get_rules
from ..models import (
    AssistantResult,
    Decision,
    DocType,
    ExtractionResult,
    MatchedTest,
    ReviewFlag,
)
from ..providers.factory import get_provider
from . import canonicalize as canon
from . import confidence as conf
from . import rules as rules_mod
from .preprocess import PreparedImage

# Bilingual (HU / EN) status messages — mirror the posting's required states.
STAGES = {
    "uploading": "Dokumentum feltöltése · Uploading document",
    "reading": "A beutaló olvasása · Reading the referral",
    "finding": "Laborvizsgálatok keresése · Finding laboratory tests",
    "pricing": "Aktuális árak ellenőrzése · Checking current prices",
    "preparing": "Eredmény összeállítása · Preparing the result",
}


def run(prepared: PreparedImage, filename: str = "") -> Iterator[tuple[str, object]]:
    catalog = get_catalog()
    rules = get_rules()
    provider = get_provider()

    yield ("uploading", STAGES["uploading"])

    # --- Extraction (classify + read) --------------------------------------
    yield ("reading", STAGES["reading"])
    extraction: ExtractionResult = provider.extract(
        prepared.image_b64, prepared.media_type, filename=filename
    )
    image_quality = min(prepared.quality_hint, extraction.overall_image_quality)

    flags: list[ReviewFlag] = []
    if image_quality < 0.6:
        flags.append(
            ReviewFlag(
                kind="low_image_quality",
                message=(
                    "A kép minősége alacsony — kérjük, töltsön fel élesebb képet. · "
                    "Low image quality — please upload a clearer image."
                ),
            )
        )

    # --- Canonicalize + apply clinic rules ---------------------------------
    yield ("finding", STAGES["finding"])
    # canonical_id -> best MatchedTest (dedup across rows / rules)
    best: dict[str, MatchedTest] = {}
    unmatched: list[str] = []

    for item in extraction.raw_items:
        if not item.checked:
            continue
        match = canon.canonicalize(item.text, catalog)
        expanded = rules_mod.expand(item.text, match.canonical_id, rules)

        if not expanded:
            unmatched.append(item.text)
            flags.append(
                ReviewFlag(kind="unmatched", message="Nem azonosított tétel · Unmatched item", raw_text=item.text)
            )
            continue

        for cid, source_rule in expanded:
            entry = catalog.get(cid)
            if entry is None:
                unmatched.append(item.text)
                continue
            # Rule-expanded members inherit a slightly reduced certainty.
            rule_certainty = 1.0 if source_rule is None else 0.95
            match_conf = match.match_confidence if source_rule is None else 0.9
            c = conf.score(item.confidence, match_conf, image_quality, rule_certainty)
            mt = MatchedTest(
                canonical_id=cid,
                official_name=entry.official_name,
                matched_from=item.text,
                code=item.code or entry.code,
                tube=item.tube or entry.tube,
                price_huf=entry.price_huf,
                fasting=entry.fasting,
                turnaround_days=entry.turnaround_days,
                prep_notes=entry.prep_notes,
                confidence=c,
                decision=conf.decide(c),
                source_rule=source_rule,
            )
            prev = best.get(cid)
            if prev is None or mt.confidence > prev.confidence:
                best[cid] = mt

    # --- Prices already attached from catalog; assemble buckets ------------
    yield ("pricing", STAGES["pricing"])
    matched: list[MatchedTest] = []
    needs_confirmation: list[MatchedTest] = []
    for mt in sorted(best.values(), key=lambda m: (-m.confidence, m.official_name)):
        if mt.price_huf is None:
            flags.append(
                ReviewFlag(kind="no_price", message="Nincs ár a listában · No price in list", raw_text=mt.official_name)
            )
        if mt.decision == Decision.accept:
            matched.append(mt)
        elif mt.decision == Decision.confirm:
            needs_confirmation.append(mt)
        else:  # reject → human review
            needs_confirmation.append(mt)
            flags.append(
                ReviewFlag(
                    kind="low_confidence",
                    message="Alacsony megbízhatóság — emberi ellenőrzés · Low confidence — human review",
                    raw_text=mt.official_name,
                )
            )

    # --- Prepare result -----------------------------------------------------
    yield ("preparing", STAGES["preparing"])
    total = sum(m.price_huf or 0 for m in matched)
    requires_human = bool(unmatched) or image_quality < 0.6 or any(
        m.decision == Decision.reject for m in best.values()
    )

    message = _summary_message(extraction.doc_type, matched, needs_confirmation, requires_human)

    result = AssistantResult(
        doc_type=extraction.doc_type,
        provider=extraction.provider,
        overall_image_quality=round(image_quality, 3),
        matched=matched,
        needs_confirmation=needs_confirmation,
        unmatched=unmatched,
        flags=flags,
        total_huf=total,
        requires_human_review=requires_human,
        message=message,
    )
    yield ("result", result)


def _summary_message(
    doc_type: DocType,
    matched: list[MatchedTest],
    needs_confirmation: list[MatchedTest],
    requires_human: bool,
) -> str:
    parts = [f"{len(matched)} vizsgálat azonosítva · {len(matched)} tests identified"]
    if needs_confirmation:
        parts.append(
            f"{len(needs_confirmation)} megerősítésre vár · {len(needs_confirmation)} awaiting confirmation"
        )
    if requires_human:
        parts.append("emberi ellenőrzés javasolt · human review recommended")
    return "; ".join(parts) + "."
