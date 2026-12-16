"""Capability profile — source of truth (mirrors the streambot profile).

PharmaGuard agents are deterministic by design (master §7: valid facts need
no LLM); this registry documents the deployment-facing capabilities of the
Hermes proxy models so callers can branch on verified facts rather than
guessing from the model name.
"""

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class ModelCapability:
    """Profile facts used by callers (mirrors the streambot capability set)."""

    streaming_supported: bool = False


# Verified profiles (mirror of the streambot companion profile):
LONGCAT_25 = ModelCapability(streaming_supported=True)  # meituan/longcat-2.5:free
SOLAR = ModelCapability(streaming_supported=True)

MODEL_CAPABILITIES: Dict[str, ModelCapability] = {
    "meituan/longcat-2.5:free": LONGCAT_25,
}

# Unknown model → conservative defaults (mirrors the streambot "Unknown model").
UNKNOWN_MODEL_CAPABILITY = ModelCapability(streaming_supported=False)


def get_model_capability(model: str) -> ModelCapability:
    """Return the capability profile for ``model`` (conservative default)."""
    return MODEL_CAPABILITIES.get(model, UNKNOWN_MODEL_CAPABILITY)
