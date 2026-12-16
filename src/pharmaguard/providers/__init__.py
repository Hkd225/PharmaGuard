"""LLM provider layer — master §7 (provider abstraction, no hardcoded keys).

- ``hermes_proxy`` — OpenAI-compatible endpoint (Hermes/Nous Portal):
  bearer token read from the LOCAL Hermes auth store, sanitized errors.
"""

from .capabilities import MODEL_CAPABILITIES, ModelCapability, get_model_capability
from .factory import build_llm_provider
from .hermes_proxy import (
    HermesCredentials,
    HermesProxyError,
    HermesProxyProvider,
    default_hermes_auth_path,
    load_hermes_credentials,
)

__all__ = [
    "MODEL_CAPABILITIES",
    "HermesCredentials",
    "HermesProxyError",
    "HermesProxyProvider",
    "ModelCapability",
    "build_llm_provider",
    "default_hermes_auth_path",
    "get_model_capability",
    "load_hermes_credentials",
]
