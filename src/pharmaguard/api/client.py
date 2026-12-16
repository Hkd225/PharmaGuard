"""HTTP client for the API — used by the Streamlit dashboard and E2E tests."""

from __future__ import annotations

from typing import Any, Dict, Optional

import httpx


class ApiClient:
    """Thin httpx client; actors identified by X-Actor-Id/X-Actor-Role (master §9)."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        actor_id: Optional[str] = None,
        actor_role: str = "qa_investigator",
        timeout: float = 120.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.actor_id = actor_id or "qa-investigator@company.local"
        self.actor_role = actor_role
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout)

    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        headers = kwargs.pop("headers", {})
        headers.setdefault("X-Actor-Id", self.actor_id)
        headers.setdefault("X-Actor-Role", self.actor_role)
        resp = self._client.request(method, path, headers=headers, **kwargs)
        data = resp.json() if resp.content else {}
        if resp.status_code >= 400:
            raise RuntimeError(f"HTTP {resp.status_code} on {path}: {data}")
        return data

    def get(self, path: str) -> Any:
        return self.request("GET", path)

    def post(self, path: str, json: Optional[Dict[str, Any]] = None) -> Any:
        return self.request("POST", path, json=json or {})

    def upload(
        self, path: str, filename: str, data: bytes, content_type: str = "application/pdf"
    ) -> Any:
        return self.request("POST", path, files={"file": (filename, data, content_type)})
