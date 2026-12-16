"""Smoke verification for the Hermes proxy provider (mirrors verify_hermes_real.py).

Prints the endpoint base URL, the active model, and the verified model
catalog — the bearer token is NEVER printed (it lives in the local Hermes
auth store). Usage:

    D:\\pharmaguard-ai\\.venv\\Scripts\\python.exe scripts\\verify_hermes_proxy.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Union

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pharmaguard.domain.settings import get_settings  # noqa: E402
from pharmaguard.providers import (  # noqa: E402
    HermesProxyError,
    HermesProxyProvider,
    get_model_capability,
    load_hermes_credentials,
)


def main() -> int:
    settings = get_settings()

    # 1. Credentials (read from the LOCAL Hermes auth store — never logged).
    try:
        load_hermes_credentials(settings.hermes_auth_path)
        cred_status = "ok"
    except HermesProxyError as exc:
        cred_status = f"unavailable ({exc})"

    # 2. Provider + catalog verification via GET /models.
    try:
        provider = HermesProxyProvider(settings=settings)
        models = provider.get_models()
    except HermesProxyError as exc:
        provider = None
        models = f"unavailable ({exc})"

    cap = get_model_capability(settings.hermes_model)
    print(f"BASE_URL    = {provider.base_url if provider else settings.hermes_base_url}")
    print(f"MODEL       = {settings.hermes_model}")
    print(f"Credentials = {cred_status}")
    print(f"models      = {len(models) if isinstance(models, list) else models}")
    if isinstance(models, list) and models:
        shown: List[str] = models[:10]
        print(f"  first: {shown}")
    print(f"capability.streaming_supported = {cap.streaming_supported}")
    if provider is not None:
        provider.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
