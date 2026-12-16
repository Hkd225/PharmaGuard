"""Settings — master §7 (provider abstraction; no hardcoded secrets)."""

from __future__ import annotations

import json

from pharmaguard.domain.enums import Environment
from pharmaguard.domain.settings import Settings, get_settings


class TestSettings:
    def test_defaults(self, monkeypatch):
        # Fresh instance with the session env override removed — true defaults (master §7).
        monkeypatch.delenv("PHARMAGUARD_ENVIRONMENT", raising=False)
        s = Settings()
        assert s.environment == Environment.LOCAL
        assert s.llm_provider == "ollama"
        assert s.llm_model == "qwen3.5:4b"
        assert s.llm_temperature == 0.0
        assert s.fallback_to_deterministic is True

    def test_env_override(self, monkeypatch):
        monkeypatch.setenv("PHARMAGUARD_ENVIRONMENT", "test")
        s = Settings()
        assert s.environment == Environment.TEST

    def test_db_url_points_inside_data_dir(self, settings):
        assert settings.db_url == f"sqlite:///{settings.sqlite_path.as_posix()}"
        assert str(settings.sqlite_path) == str(settings.data_dir / "pharmaguard.db")

    def test_no_secrets_in_dump(self, settings):
        assert settings.openai_api_key is None
        dumped = json.dumps(settings.model_dump(mode="json"), default=str)
        assert "sk-" not in dumped

    def test_get_settings_cached(self, settings):
        assert get_settings() is get_settings()
