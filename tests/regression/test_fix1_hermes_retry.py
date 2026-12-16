"""Regression: Hermes proxy retries 429/5xx with capped backoff and safe errors."""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from pharmaguard.domain.settings import Settings
from pharmaguard.providers import HermesProxyProvider
from pharmaguard.providers.hermes_proxy import HermesProxyError, load_hermes_credentials

TOKEN = "regression-bearer-token"


def _credentials(tmp_path: Path) -> tuple:
    path = tmp_path / "auth.json"
    path.write_text(json.dumps({
        "providers": {"nous": {
            "agent_key": TOKEN,
            "inference_base_url": "https://example.test/v1/",
            "expires_at": "2099-01-01T00:00:00Z",
        }}
    }), encoding="utf-8")
    settings = Settings(llm_provider="hermes_proxy", hermes_auth_path=path)
    return settings, load_hermes_credentials(path)


def _ok_response() -> httpx.Response:
    return httpx.Response(200, json={
        "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]
    })


def test_429_is_retried_then_succeeds(tmp_path: Path):
    settings, creds = _credentials(tmp_path)
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0"},
                                  json={"message": "rate limited"})
        return _ok_response()

    provider = HermesProxyProvider(
        settings=settings, credentials=creds,
        transport=httpx.MockTransport(handler),
        max_attempts=3, retry_base_delay=0.01, retry_max_delay=0.02,
    )
    try:
        assert provider.chat([{"role": "user", "content": "hi"}]) == "ok"
        assert calls["n"] == 2
    finally:
        provider.close()


def test_exhausted_retries_report_attempts_and_hide_token(tmp_path: Path):
    settings, creds = _credentials(tmp_path)
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429, text=f"rate limited {TOKEN}")

    provider = HermesProxyProvider(
        settings=settings, credentials=creds,
        transport=httpx.MockTransport(handler),
        max_attempts=3, retry_base_delay=0.01, retry_max_delay=0.02,
    )
    try:
        with pytest.raises(HermesProxyError) as exc:
            provider.chat([{"role": "user", "content": "hi"}])
        assert calls["n"] == 3
        assert "after 3 attempts" in str(exc.value)
        assert TOKEN not in str(exc.value)
    finally:
        provider.close()


def test_success_is_not_retried(tmp_path: Path):
    settings, creds = _credentials(tmp_path)
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return _ok_response()

    provider = HermesProxyProvider(
        settings=settings, credentials=creds,
        transport=httpx.MockTransport(handler),
        max_attempts=3, retry_base_delay=0.01,
    )
    try:
        provider.chat([{"role": "user", "content": "hi"}])
        assert calls["n"] == 1
    finally:
        provider.close()
