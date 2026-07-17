"""Environment-driven configuration.

Reads from process env (populated from `.env` by the runner or Docker). Kept
dependency-free on purpose so the scaffold starts with zero optional installs.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR.parent / "static"


def _load_dotenv() -> None:
    """Minimal .env loader (no python-dotenv dependency)."""
    for candidate in (BASE_DIR.parent.parent / ".env", BASE_DIR.parent / ".env"):
        if candidate.exists():
            for line in candidate.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                key, val = key.strip(), val.strip()
                # Do not overwrite values already set in the real environment.
                os.environ.setdefault(key, val)
            return


_load_dotenv()


def _f(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _i(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    provider: str = field(default_factory=lambda: os.environ.get("AI_PROVIDER", "mock").lower())

    anthropic_api_key: str = field(default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY", ""))
    anthropic_model: str = field(default_factory=lambda: os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-8"))
    openai_api_key: str = field(default_factory=lambda: os.environ.get("OPENAI_API_KEY", ""))
    openai_model: str = field(default_factory=lambda: os.environ.get("OPENAI_MODEL", "gpt-4o"))
    gemini_api_key: str = field(default_factory=lambda: os.environ.get("GEMINI_API_KEY", ""))
    gemini_model: str = field(default_factory=lambda: os.environ.get("GEMINI_MODEL", "gemini-2.5-pro"))

    price_source: str = field(default_factory=lambda: os.environ.get("PRICE_SOURCE", "sample_csv"))
    google_sheets_id: str = field(default_factory=lambda: os.environ.get("GOOGLE_SHEETS_ID", ""))
    google_service_account_json: str = field(
        default_factory=lambda: os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    )

    confidence_accept: float = field(default_factory=lambda: _f("CONFIDENCE_ACCEPT", 0.85))
    confidence_confirm: float = field(default_factory=lambda: _f("CONFIDENCE_CONFIRM", 0.55))

    temp_upload_ttl_seconds: int = field(default_factory=lambda: _i("TEMP_UPLOAD_TTL_SECONDS", 300))
    max_upload_mb: int = field(default_factory=lambda: _i("MAX_UPLOAD_MB", 15))

    host: str = field(default_factory=lambda: os.environ.get("HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: _i("PORT", 8000))


settings = Settings()
