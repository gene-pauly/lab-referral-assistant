"""Mock provider — runs the full pipeline + UI with NO API keys.

It returns scripted extractions for the two client sample archetypes (SYNLAB
checkbox form, handwritten free-text note), so the pilot demo works offline and
deterministically. Document type is chosen by an image-size/aspect heuristic
(or a filename hint), mirroring what a real vision model classifies.

Set AI_PROVIDER=anthropic to replace this with genuine Claude vision extraction.
"""
from __future__ import annotations

import base64
import json
from io import BytesIO

from ..config import DATA_DIR
from ..models import ExtractionResult
from .base import AIProvider

_MOCK = json.loads((DATA_DIR / "mock_extractions.json").read_text(encoding="utf-8"))


def _image_area(image_bytes: bytes) -> tuple[int, int]:
    """Return (width, height); (0, 0) if Pillow is unavailable/undecodable."""
    try:
        from PIL import Image  # optional dependency
        with Image.open(BytesIO(image_bytes)) as im:
            return im.size
    except Exception:
        return (0, 0)


class MockProvider(AIProvider):
    name = "mock"

    def extract(self, image_b64: str, media_type: str, filename: str = "") -> ExtractionResult:
        archetype = self._classify(image_b64, filename)
        payload = dict(_MOCK[archetype])  # copy
        payload.pop("_comment", None)
        result = ExtractionResult.model_validate(payload)
        result.provider = "mock"
        return result

    @staticmethod
    def _classify(image_b64: str, filename: str) -> str:
        fn = filename.lower()
        # 1) filename hints (useful for scripted demos / tests)
        if any(k in fn for k in ("note", "hand", "kerem", "free", "gyermek", "hla")):
            return "freetext"
        if any(k in fn for k in ("form", "synlab", "referral", "lab", "grid")):
            return "form"
        # 2) size/aspect heuristic — the SYNLAB grid is large & landscape;
        #    the handwritten note is a small landscape strip.
        try:
            image_bytes = base64.b64decode(image_b64)
        except Exception:
            return "form"
        w, h = _image_area(image_bytes)
        area = w * h
        if area == 0:
            # Pillow unavailable — default to the richer 'form' demo.
            return "form"
        aspect = (w / h) if h else 1.0
        if area >= 400_000 and 1.15 <= aspect <= 2.0:
            return "form"
        return "freetext"
