"""HermesProxyProvider — OpenAI-compatible endpoint (Hermes/Nous Portal).

Mirrors the provider shape used by the streambot companion (same pattern as
``openai_compatible``/``openrouter`` in PharmaGuard):

- Base URL: ``Settings.hermes_base_url`` (default
  ``https://inference-api.nousresearch.com/v1``).
- Credentials: bearer token read from the LOCAL Hermes auth store
  (``%LOCALAPPDATA%\\hermes\\auth.json``) — never placed in ``.env``, never
  logged. ``agent_key`` or ``access_token`` from the ``nous`` provider entry
  is used as the bearer.
- Errors are sanitized — the bearer token never appears in messages.

Master §7: provider abstraction; deterministic mode (``llm_provider ==
"deterministic"``) remains the default — this provider is opt-in.
"""

from __future__ import annotations

import json
import logging
import os
import random
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from ..domain.settings import Settings, get_settings


logger = logging.getLogger(__name__)


class HermesProxyError(RuntimeError):
    """Sanitized Hermes proxy error — the bearer token never included."""


def default_hermes_auth_path() -> Path:
    """Default Hermes auth store path (mirrors the streambot default)."""
    loc = os.environ.get("LOCALAPPDATA")
    base = Path(loc) if loc else Path.home() / "AppData" / "Local"
    return base / "hermes" / "auth.json"


def _sanitize(text: str, bearer_token: str = "") -> str:
    """Replace the bearer token and truncate for log/error safety."""
    if bearer_token:
        text = text.replace(bearer_token, "***")
    return text[:500]


@dataclass(frozen=True)
class HermesCredentials:
    """Credentials + metadata read from the local Hermes auth store."""

    bearer_token: str
    base_url: str
    auth_path: Path
    expires_at: Optional[datetime] = None

    @property
    def is_expired(self) -> bool:
        return (
            self.expires_at is not None
            and datetime.now(timezone.utc) >= self.expires_at
        )


def _parse_expires_at(raw: Any) -> Optional[datetime]:
    if not raw:
        return None
    text = str(raw).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def load_hermes_credentials(path: Optional[Path] = None) -> HermesCredentials:
    """Read bearer + base URL from the local Hermes auth store (never logs the token).

    Uses ``try/except`` for a missing or unreadable store (mirrors the
    streambot pattern) and raises a sanitized ``HermesProxyError``.
    """
    auth_path = Path(path) if path is not None else default_hermes_auth_path()
    if not auth_path.is_file():
        raise HermesProxyError(f"Hermes auth store not found: {auth_path}")
    try:
        store = json.loads(auth_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HermesProxyError(f"Hermes auth store unreadable: {_sanitize(str(exc))}") from exc
    nous = (store.get("providers") or {}).get("nous") or {}
    bearer = nous.get("agent_key") or nous.get("access_token")
    raw_base = str(nous.get("inference_base_url") or "").rstrip("/")
    if not bearer or not raw_base:
        raise HermesProxyError(
            "Hermes auth store: 'nous' provider entry missing "
            "agent_key/access_token or inference_base_url"
        )
    return HermesCredentials(
        bearer_token=bearer,
        base_url=raw_base,
        auth_path=auth_path,
        expires_at=_parse_expires_at(nous.get("expires_at")),
    )


class HermesProxyProvider:
    """OpenAI-compatible chat provider for Hermes Nous Portal.

    Request shape (mirrors the streambot proxy):
    ``{"model": ..., "messages": [...], "temperature": ..., "max_tokens": ...}``
    with ``Authorization: Bearer <token>``.
    """

    def __init__(
        self,
        settings: Optional[Settings] = None,
        credentials: Optional[HermesCredentials] = None,
        transport: Optional[httpx.BaseTransport] = None,
        timeout: Optional[float] = None,
        max_attempts: int = 3,
        retry_base_delay: float = 0.5,
        retry_max_delay: float = 8.0,
    ):
        self._max_attempts = max(1, max_attempts)
        self._retry_base_delay = max(0.0, retry_base_delay)
        self._retry_max_delay = max(self._retry_base_delay, retry_max_delay)
        self._settings = settings or get_settings()
        self._credentials = credentials or load_hermes_credentials(
            self._settings.hermes_auth_path
        )
        if self._credentials.is_expired:
            raise HermesProxyError(
                "Hermes auth store: 'nous' token expired — re-login in Hermes"
            )
        self._timeout = (
            self._settings.llm_timeout_seconds if timeout is None else timeout
        )
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=self._timeout,
            transport=transport,
        )

    @property
    def base_url(self) -> str:
        """Effective endpoint base URL (``inference_base_url`` or settings)."""
        return self._credentials.base_url or self._settings.hermes_base_url

    @property
    def model(self) -> str:
        """Active model name (``hermes_model`` or ``llm_model``)."""
        return self._settings.hermes_model or self._settings.llm_model

    @property
    def expires_at(self) -> Optional[datetime]:
        return self._credentials.expires_at

    def _retry_delay(self, response: Optional[httpx.Response], attempt: int) -> float:
        """Respect Retry-After when present; otherwise capped exponential backoff + jitter."""
        if response is not None:
            raw = response.headers.get("retry-after")
            if raw:
                try:
                    return min(float(raw), self._retry_max_delay)
                except ValueError:
                    pass
        backoff = min(
            self._retry_base_delay * (2 ** max(0, attempt - 1)),
            self._retry_max_delay,
        )
        return backoff + random.uniform(0, backoff * 0.25)

    def _request(
        self, method: str, path: str, payload: Optional[Dict[str, Any]] = None
    ) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self._credentials.bearer_token}"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        token = self._credentials.bearer_token
        last_response: Optional[httpx.Response] = None
        for attempt in range(1, self._max_attempts + 1):
            try:
                response = self._client.request(method, path, json=payload, headers=headers)
                if response.status_code not in (429, 500, 502, 503, 504):
                    response.raise_for_status()
                    return response
                last_response = response
                if attempt < self._max_attempts:
                    delay = self._retry_delay(response, attempt)
                    logger.warning(
                        "Hermes proxy HTTP %s on %s; retry %d/%d after %.2fs",
                        response.status_code, path, attempt, self._max_attempts, delay,
                    )
                    time.sleep(delay)
                    continue
                body = _sanitize(response.text[:500], token)
                raise HermesProxyError(
                    f"Hermes proxy: HTTP {response.status_code} on {path} "
                    f"after {attempt} attempts: {body}"
                )
            except httpx.HTTPStatusError as exc:
                body = _sanitize(exc.response.text[:500], token)
                raise HermesProxyError(
                    f"Hermes proxy: HTTP {exc.response.status_code} on {path}: {body}"
                ) from exc
            except httpx.HTTPError as exc:
                if attempt < self._max_attempts:
                    delay = self._retry_delay(None, attempt)
                    logger.warning(
                        "Hermes proxy request failed on %s; retry %d/%d after %.2fs",
                        path, attempt, self._max_attempts, delay,
                    )
                    time.sleep(delay)
                    continue
                raise HermesProxyError(
                    f"Hermes proxy: request failed on {path} after "
                    f"{attempt} attempts: {_sanitize(str(exc), token)}"
                ) from exc
        if last_response is not None:
            raise HermesProxyError(
                f"Hermes proxy: request on {path} exhausted retries without response"
            )
        raise HermesProxyError(f"Hermes proxy: request on {path} failed")

    def chat(
        self,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """Send an OpenAI-compatible chat request; return the message content."""
        payload = {
            "model": model or self.model,
            "messages": messages,
            "temperature": (
                self._settings.llm_temperature
                if temperature is None
                else temperature
            ),
            "max_tokens": (
                self._settings.llm_max_tokens if max_tokens is None else max_tokens
            ),
        }
        response = self._request("POST", "/chat/completions", payload=payload)
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            return content if content else ""
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            token = self._credentials.bearer_token
            raise HermesProxyError(
                "Hermes proxy: unexpected response shape from /chat/completions"
                f" ({_sanitize(repr(exc), token)})"
            ) from exc

    def get_models(self) -> List[str]:
        """GET /models — catalog verification (never the token in errors)."""
        response = self._request("GET", "/models")
        data = response.json()
        return [str(m.get("id")) for m in data.get("data", []) if m.get("id")]

    def close(self) -> None:
        self._client.close()
