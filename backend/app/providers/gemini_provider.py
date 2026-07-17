"""Google Gemini vision adapter — stub proving provider swappability.

Fill in with the google-genai SDK (responseSchema / responseMimeType application
json) during the pilot if the client selects Gemini. Same contract as the others.
"""
from __future__ import annotations

from ..models import ExtractionResult
from .base import AIProvider


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self) -> None:
        raise NotImplementedError(
            "Gemini adapter is a stub. Implement extract() with Gemini vision + "
            "responseSchema JSON output, mirroring anthropic_provider.py, then set "
            "AI_PROVIDER=gemini."
        )

    def extract(self, image_b64: str, media_type: str, filename: str = "") -> ExtractionResult:  # pragma: no cover
        raise NotImplementedError
