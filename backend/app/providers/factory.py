"""Provider selection — the one place that knows about concrete adapters."""
from __future__ import annotations

from functools import lru_cache

from ..config import settings
from .base import AIProvider


@lru_cache(maxsize=1)
def get_provider() -> AIProvider:
    name = settings.provider
    if name == "mock":
        from .mock import MockProvider
        return MockProvider()
    if name == "anthropic":
        from .anthropic_provider import AnthropicProvider
        return AnthropicProvider()
    if name == "openai":
        from .openai_provider import OpenAIProvider
        return OpenAIProvider()
    if name == "gemini":
        from .gemini_provider import GeminiProvider
        return GeminiProvider()
    raise ValueError(f"Unknown AI_PROVIDER={name!r} (use mock|anthropic|openai|gemini)")
