"""Settings — pydantic-settings (master §7: provider abstraction, no hardcoded keys).

Environment variables use the ``PHARMAGUARD_`` prefix (master §9.1: secrets
via environment variables). Deterministic demo mode (master §7):
``fallback_to_deterministic`` + ``llm_provider == "deterministic"`` — the
system must remain usable without any external LLM provider.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Literal, Optional

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .enums import Environment


def _project_root() -> Path:
    # D:\pharmaguard-ai (this file: src/pharmaguard/domain/settings.py → parents[3])
    return Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PHARMAGUARD_",
        env_file=".env",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    app_name: str = "PharmaGuard AI"
    app_version: str = "0.1.0"
    environment: Environment = Environment.LOCAL
    # Explicit operating mode. `demo` uses the isolated demo database;
    # `pilot` uses a separate persistent database; never a silent fallback.
    mode: Literal["demo", "pilot", "test", "local"] = "demo"

    # Paths (master §8: local-first; data dir is configurable)
    data_dir: Path = Field(default_factory=lambda: _project_root() / "data")

    # LLM — provider abstraction (master §7). Credentials only via env (§9.1).
    llm_provider: Literal[
        "ollama", "openai_compatible", "openrouter", "hermes_proxy", "deterministic"
    ] = "ollama"
    llm_model: str = "qwen3.5:4b"
    llm_base_url: str = "http://localhost:11434"
    openai_compatible_base_url: str = "https://api.openai.com/v1"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openai_api_key: Optional[SecretStr] = None  # never logged/dumped (§9.1)
    # Hermes proxy — OpenAI-compatible endpoint (Hermes/Nous Portal; master §7).
    # Credentials are read from the LOCAL Hermes auth store, never from env.
    hermes_base_url: str = "https://inference-api.nousresearch.com/v1"
    hermes_model: str = "meituan/longcat-2.5:free"
    hermes_auth_path: Optional[Path] = None  # default %LOCALAPPDATA%\hermes\auth.json
    llm_timeout_seconds: float = Field(default=120.0, gt=0)
    llm_max_retries: int = Field(default=3, ge=0)
    llm_max_tokens: int = Field(default=4096, ge=1)
    llm_agent_mode: str = "off"  # off | shadow (LLM shadow output, deterministic remains authoritative)
    llm_max_concurrency: int = Field(default=1, ge=1)
    # Authentication. `legacy` keeps X-Actor-* for the existing prototype/tests;
    # `token` requires a validated Bearer token (signature + expiry + issuer).
    retrieval_mode: str = "hybrid"  # hybrid | bm25 | semantic
    embedding_provider: str = ""  # | semantic | hash | ollama
    embedding_model: str = "all-MiniLM-L6-v2"
    auth_mode: str = "legacy"
    auth_secret: Optional[str] = None
    auth_issuer: str = "pharmaguard"
    auth_token_ttl_seconds: int = Field(default=3600, gt=0)
    # OIDC (optional; requires the `oidc` extra)
    oidc_issuer: str = ""
    oidc_client_id: str = ""
    oidc_client_secret: Optional[SecretStr] = None  # never logged/committed
    oidc_client_secret_file: Optional[Path] = None  # protected external file
    oidc_redirect_uri: str = ""
    oidc_allowed_tenant_id: str = ""
    oidc_audience: Optional[str] = None
    oidc_role_claim: str = "role"
    oidc_role_map: str = "{}"  # JSON external-role -> internal RoleName
    oidc_default_role: str = "qa_investigator"
    oidc_jwks_cache_seconds: int = Field(default=300, ge=0)
    llm_temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    fallback_to_deterministic: bool = True

    # Governance & security (master §6/§9/§10)
    admin_usernames: List[str] = Field(default_factory=lambda: ["qa-investigator@company.local"])
    require_human_approval_for_sop: bool = True
    allowed_upload_types: List[str] = Field(
        default_factory=lambda: [".pdf", ".docx", ".csv", ".txt"]
    )
    max_upload_size_mb: int = Field(default=50, ge=1)
    max_documents_per_investigation: int = Field(default=50, ge=1)

    # Retrieval defaults (master §B)
    bm25_top_k: int = Field(default=10, ge=1, le=100)
    vector_top_k: int = Field(default=10, ge=1, le=100)
    evidence_limit: int = Field(default=8, ge=1, le=100)
    rrf_k: int = Field(default=60, ge=1)
    similarity_threshold: float = Field(default=0.3, ge=0.0, le=1.0)
    recall_at_ks: List[int] = Field(default_factory=lambda: [1, 5, 10])

    @field_validator("recall_at_ks", mode="after")
    @classmethod
    def _recall_at_ks_positive(cls, v: List[int]) -> List[int]:
        if any(x < 1 for x in v):
            raise ValueError("recall_at_ks must be positive integers")
        return v

    # Server
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: List[str] = Field(default_factory=list)

    # Logging & audit (master §9.4)
    log_level: str = "INFO"
    audit_enabled: bool = True
    retention_days: int = Field(default=2555)  # ~7 years of GMP records

    # ---- derived properties ------------------------------------------------
    @property
    def documents_dir(self) -> Path:
        return self.data_dir / "original_documents"

    @property
    def index_dir(self) -> Path:
        return self.data_dir / "indexes"

    @property
    def sqlite_path(self) -> Path:
        return self.data_dir / "pharmaguard.db"

    @property
    def db_url(self) -> str:
        # Verified empirically (master §8): create_engine accepts this form.
        return f"sqlite:///{self.sqlite_path.as_posix()}"

    @property
    def is_deterministic_mode(self) -> bool:
        return self.llm_provider == "deterministic"


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings() -> None:
    """Clear the cached singleton (tests / runtime reconfiguration)."""
    global _settings
    _settings = None
