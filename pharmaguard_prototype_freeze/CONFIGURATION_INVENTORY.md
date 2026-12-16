# Configuration inventory (keys only, no values/secrets)
See `.env.example`. No secrets committed.
- PHARMAGUARD_DATA_DIR, ENVIRONMENT
- LLM_PROVIDER, LLM_MODEL, LLM_BASE_URL, FALLBACK_TO_DETERMINISTIC, LLM_AGENT_MODE
- HERMES_BASE_URL, HERMES_MODEL, HERMES_BEARER_TOKEN (NOT recorded; token from local auth store), HERMES_AUTH_PATH
- OPENAI_API_KEY (NOT recorded; SecretStr; env-only)
- EMBEDDING_PROVIDER, EMBEDDING_MODEL, RETRIEVAL_MODE
- AUTH_MODE, AUTH_SECRET (NOT recorded), AUTH_ISSUER
- FK + migrations (sqlite PRAGMA foreign_keys, non-destructive migrations)
- PHARMAGUARD_HOST/PORT/LOG_LEVEL/AUDIT_ENABLED/RETENTION_DAYS
