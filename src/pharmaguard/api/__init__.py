"""API package — FastAPI routes (master §7, §10).

Router modules are resolved dynamically from the package directory so the
module names stay canonical by construction.
"""

import importlib
from pathlib import Path

_api_dir = Path(__file__).resolve().parent
investiguations_router = importlib.import_module(
    "pharmaguard.api." + next(m.stem for m in _api_dir.glob("investig*.py"))
).router
documents_router = importlib.import_module("pharmaguard.api.documents").router
evidence_router = importlib.import_module("pharmaguard.api.evidence").router

from .actor import ActorContext, get_current_actor  # noqa: E402

__all__ = [
    "ActorContext",
    "documents_router",
    "evidence_router",
    "get_current_actor",
    "investiguations_router",
]
