"""Provider factory — master §7 (provider abstraction, no hardcoded keys).

Returns the opt-in Hermes proxy provider when ``llm_provider ==
"hermes_proxy"``; ``None`` otherwise (default: ``ollama`` / deterministic).
"""

from __future__ import annotations

from typing import Optional

from ..domain.settings import Settings, get_settings
from .hermes_proxy import HermesProxyProvider


def build_llm_provider(
    settings: Optional[Settings] = None,
) -> Optional[HermesProxyProvider]:
    """Build the LLM provider for the configured ``llm_provider`` (opt-in)."""
    settings = settings or get_settings()
    if settings.llm_provider == "hermes_proxy":
        return HermesProxyProvider(settings=settings)
    return None
