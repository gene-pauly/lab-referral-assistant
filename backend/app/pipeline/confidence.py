"""Confidence scoring + the safe-failure decision gate.

score = extractor_conf × match_conf × image_quality × rule_certainty

The gate turns scores into one of three safe actions (accept / confirm / reject),
implementing the posting's requirement that the system must not guess: low-signal
items are routed to user confirmation or human review, never silently included.
"""
from __future__ import annotations

from ..config import settings
from ..models import Decision


def score(extractor_conf: float, match_conf: float, image_quality: float, rule_certainty: float = 1.0) -> float:
    val = extractor_conf * match_conf * max(0.05, image_quality) * rule_certainty
    return round(max(0.0, min(1.0, val)), 3)


def decide(confidence: float) -> Decision:
    if confidence >= settings.confidence_accept:
        return Decision.accept
    if confidence >= settings.confidence_confirm:
        return Decision.confirm
    return Decision.reject
