"""Unit tests for the Hermes proxy provider (mirrors the streambot profile).

Covers: credential loading from the LOCAL Hermes auth store, expired/missing
stores, chat parsing, sanitized errors (token never shown), GET /models, the
factory, and the capability profile. Network is faked with ``httpx.MockTransport``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import httpx
import pytest

from pharmaguard.domain.settings import Settings
from pharmaguard.providers import (
    HermesProxyProvider,
    build_llm_provider,
    get_model_capability,
    load_hermes_credentials,
)
from pharmaguard.providers.hermes_proxy import (
    HermesProxyError,
    HermesCredentials,
    default_hermes_auth_path,
)

TOKEN = "test-bearer-token"
FUTURE_EXPIRY = "2099-11-21T12:00:00Z"
PAST_EXPIRY = "2000-01-01T00:00:00Z"


def _auth_json(
    *,
    bearer: str = TOKEN,
    base_url: str = "https://inference-api.nousresearch.com/v1/",
    expires_at: str = FUTURE_EXPIRY,
) -> Dict:
    return {
        "providers": {
            "nous": {
                "agent_key": bearer,
                "access_token": "test-access-token",
                "inference_base_url": base_url,
                "expires_at": expires_at,
            }
        }
    }


def _write_auth_store(tmp_path: Path, payload: Dict) -> Path:
    path = tmp_path / "auth.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _credentials(tmp_path: Path, payload: Dict) -> HermesCredentials:
    return load_hermes_credentials(_write_auth_store(tmp_path, payload))


def _provider(
    handler, settings: Settings, credentials: HermesCredentials
) -> HermesProxyProvider:
    return HermesProxyProvider(
        settings=settings,
        credentials=credentials,
        transport=httpx.MockTransport(handler),
    )


# ---------------------------------------------------------------------------
# Credential loading (mirrors: try/except for missing file; bearer not logged)
# ---------------------------------------------------------------------------

def test_load_credentials_reads_auth_store(tmp_path: Path):
    creds = _credentials(tmp_path, _auth_json())
    assert creds.bearer_token == TOKEN
    # Base URL is rstripped — ends with /v1.
    assert creds.base_url == "https://inference-api.nousresearch.com/v1"
    assert creds.is_expired is False
    assert creds.auth_path.is_file()


def test_load_credentials_prefers_agent_key(tmp_path: Path):
    payload = _auth_json(bearer="agent-key-value")
    creds = _credentials(tmp_path, payload)
    assert creds.bearer_token == "agent-key-value"


def test_load_credentials_uses_access_token_fallback(tmp_path: Path):
    payload = _auth_json(bearer="")
    creds = _credentials(tmp_path, payload)
    assert creds.bearer_token == "test-access-token"


def test_load_credentials_missing_store_raises_sanitized(tmp_path: Path):
    with pytest.raises(HermesProxyError) as excinfo:
        load_hermes_credentials(tmp_path / "does-not-exist.json")
    assert "not found" in str(excinfo.value)
    assert TOKEN not in str(excinfo.value)


def test_load_credentials_expired_store(tmp_path: Path):
    creds = _credentials(tmp_path, _auth_json(expires_at=PAST_EXPIRY))
    assert creds.is_expired is True
    with pytest.raises(HermesProxyError):
        HermesProxyProvider(
            settings=Settings(),
            credentials=creds,
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json={})),
        )


def test_default_auth_path_shape():
    path = default_hermes_auth_path()
    assert path.name == "auth.json"
    assert path.parent.name == "hermes"


# ---------------------------------------------------------------------------
# Chat (OpenAI-compatible request shape; parsed response)
# ---------------------------------------------------------------------------

def _chat_handler(captured: Dict):
    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["json"] = json.loads(request.content)
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "Hello from proxy"}}]}
        )

    return handler


def test_chat_parses_message_content(tmp_path: Path):
    settings = Settings(llm_provider="hermes_proxy", hermes_model="meituan/longcat-2.5:free")
    creds = _credentials(tmp_path, _auth_json())
    captured: Dict = {}
    provider = _provider(_chat_handler(captured), settings, creds)
    try:
        content = provider.chat(
            [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}],
            max_tokens=64,
        )
        assert content == "Hello from proxy"
        # Request shape — mirrors the streambot proxy: bearer + chat payload.
        assert captured["url"].startswith(creds.base_url)
        assert captured["url"].endswith("/chat/completions")
        assert captured["headers"]["authorization"] == f"Bearer {TOKEN}"
        assert captured["json"]["model"] == "meituan/longcat-2.5:free"
        assert captured["json"]["messages"][0]["role"] == "system"
        assert captured["json"]["max_tokens"] == 64
    finally:
        provider.close()


def test_chat_error_is_sanitized(tmp_path: Path):
    settings = Settings(llm_provider="hermes_proxy")
    creds = _credentials(tmp_path, _auth_json())

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401, text=f"unauthorized: bad token {TOKEN}"
        )

    provider = _provider(handler, settings, creds)
    try:
        with pytest.raises(HermesProxyError) as excinfo:
            provider.chat([{"role": "user", "content": "hi"}])
        assert TOKEN not in str(excinfo.value)
        assert "401" in str(excinfo.value)
    finally:
        provider.close()


def test_chat_unexpected_shape_is_sanitized(tmp_path: Path):
    settings = Settings(llm_provider="hermes_proxy")
    creds = _credentials(tmp_path, _auth_json())
    provider = _provider(lambda request: httpx.Response(200, json={"error": "x"}), settings, creds)
    try:
        with pytest.raises(HermesProxyError) as excinfo:
            provider.chat([{"role": "user", "content": "hi"}])
        assert TOKEN not in str(excinfo.value)
    finally:
        provider.close()


# ---------------------------------------------------------------------------
# GET /models (catalog verification) + capability profile
# ---------------------------------------------------------------------------

def test_get_models_returns_ids(tmp_path: Path):
    settings = Settings(llm_provider="hermes_proxy")
    creds = _credentials(tmp_path, _auth_json())

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).endswith("/models")
        return httpx.Response(
            200,
            json={"data": [{"id": "meituan/longcat-2.5:free"}, {"id": ""}, {"id": "upstage/solar-mini4:free"}]},
        )

    provider = _provider(handler, settings, creds)
    try:
        assert provider.get_models() == ["meituan/longcat-2.5:free", "upstage/solar-mini4:free"]
    finally:
        provider.close()


def test_get_models_error_is_sanitized(tmp_path: Path):
    settings = Settings(llm_provider="hermes_proxy")
    creds = _credentials(tmp_path, _auth_json())
    provider = _provider(
        lambda request: httpx.Response(500, text=f"boom {TOKEN}"), settings, creds
    )
    try:
        with pytest.raises(HermesProxyError) as excinfo:
            provider.get_models()
        assert TOKEN not in str(excinfo.value)
    finally:
        provider.close()


# ---------------------------------------------------------------------------
# Factory + capability profile
# ---------------------------------------------------------------------------

def test_factory_returns_provider_for_hermes_proxy(tmp_path: Path):
    auth_path = _write_auth_store(tmp_path, _auth_json())
    settings = Settings(llm_provider="hermes_proxy", hermes_auth_path=auth_path)
    provider = build_llm_provider(settings)
    assert isinstance(provider, HermesProxyProvider)
    assert provider.base_url == "https://inference-api.nousresearch.com/v1"
    assert provider.model == "meituan/longcat-2.5:free"
    provider.close()


def test_factory_returns_none_for_other_providers():
    for provider_name in ("ollama", "openai_compatible", "openrouter", "deterministic"):
        settings = Settings(llm_provider=provider_name)
        assert build_llm_provider(settings) is None


def test_capability_profile():
    assert get_model_capability("meituan/longcat-2.5:free").streaming_supported is True
    assert get_model_capability("some/unknown:free").streaming_supported is False
