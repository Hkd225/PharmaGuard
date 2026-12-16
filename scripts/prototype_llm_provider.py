"""PROTOTYPE — jalur UTAMA memakai API key (Gemini / AI lain / Hermes).

Standalone, tidak mengubah agent maupun pipeline produksi (agent tetap deterministik).
Semua kredensial dibaca dari environment / .env. Token atau API key TIDAK PERNAH dicetak.
Auth store Hermes lokal (%LOCALAPPDATA%\\hermes\\auth.json) HANYA fallback bila
PHARMAGUARD_HERMES_BEARER_TOKEN tidak diisi.

Tiga jalur API key (pilih salah satu, isi di .env):
  A. PHARMAGUARD_GEMINI_API_KEY      -> endpoint OpenAI-compatible Google
  B. PHARMAGUARD_OPENAI_API_KEY      -> OpenAI / OpenRouter / AI proxy lain
  C. PHARMAGUARD_HERMES_BEARER_TOKEN -> gateway Hermes dengan token sendiri

Contoh pakai (dari D:\\pharmaguard-ai):

    # 1) Hermes proxy (uses the token from %LOCALAPPDATA%\\hermes\\auth.json)
    python scripts/prototype_llm_provider.py --provider hermes --ask "Jelaskan singkat GMP"

    # 2) Gemini (isi PHARMAGUARD_GEMINI_API_KEY di .env lebih dulu)
    python scripts/prototype_llm_provider.py --provider gemini --ask "Jelaskan singkat GMP"

    # 3) Model free lain / override model
    python scripts/prototype_llm_provider.py --provider hermes \
        --model tencent/hy4-flash:free --max-tokens 4000 --ask "..."

    # List available models
    python scripts/prototype_llm_provider.py --provider hermes --list-models

Catatan: ini prototype. Untuk memakai model di dalam pipeline investigasi, agent
harus diubah agar memanggil provider (self.llm saat ini tidak pernah dipanggil).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HERMES_BASE = "https://inference-api.nousresearch.com/v1"
DEFAULT_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_OPENAI_BASE = "https://api.openai.com/v1"


def load_dotenv(path: Path) -> None:
    """Env asli menang; .env hanya mengisi yang belum ada."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value:
            os.environ.setdefault(key, value)


def load_hermes_auth() -> Dict[str, Any]:
    """Baca bearer token dari auth store Hermes lokal (tidak pernah dicetak)."""
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    path = base / "hermes" / "auth.json"
    if not path.is_file():
        return {}
    try:
        store = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    nous = (store.get("providers") or {}).get("nous") or {}
    return {
        "bearer": nous.get("agent_key") or nous.get("access_token"),
        "base_url": nous.get("inference_base_url"),
        "path": path,
    }


def sanitize(text: str, secret: str = "") -> str:
    if secret:
        text = text.replace(secret, "***")
    return text[:600]


@dataclass
class ProviderConfig:
    name: str
    base_url: str
    api_key: str
    model: str
    key_source: str


def resolve(provider: str, model_arg: Optional[str]) -> ProviderConfig:
    if provider == "hermes":
        auth = load_hermes_auth()
        key = os.environ.get("PHARMAGUARD_HERMES_BEARER_TOKEN") or auth.get("bearer") or ""
        base = os.environ.get("PHARMAGUARD_HERMES_BASE_URL") or auth.get("base_url") or DEFAULT_HERMES_BASE
        model = model_arg or os.environ.get("PHARMAGUARD_HERMES_MODEL") or "upstage/solar-mini4:free"
        source = "env PHARMAGUARD_HERMES_BEARER_TOKEN" if os.environ.get(
            "PHARMAGUARD_HERMES_BEARER_TOKEN") else "auth store Hermes lokal"
        if not key:
            raise SystemExit(
                "Token Hermes tidak ditemukan. Isi PHARMAGUARD_HERMES_BEARER_TOKEN di .env "
                "atau login via Hermes agar auth.json tersedia."
            )
    elif provider == "gemini":
        key = os.environ.get("PHARMAGUARD_GEMINI_API_KEY") or ""
        base = os.environ.get("PHARMAGUARD_GEMINI_BASE_URL") or DEFAULT_GEMINI_BASE
        model = model_arg or os.environ.get("PHARMAGUARD_GEMINI_MODEL") or "gemini-2.0-flash"
        source = "env PHARMAGUARD_GEMINI_API_KEY"
        if not key:
            raise SystemExit(
                "PHARMAGUARD_GEMINI_API_KEY kosong. Isi di .env (lihat .env.example)."
            )
    elif provider == "openai":
        key = os.environ.get("PHARMAGUARD_OPENAI_API_KEY") or ""
        base = os.environ.get("PHARMAGUARD_OPENAI_BASE_URL") or DEFAULT_OPENAI_BASE
        model = model_arg or os.environ.get("PHARMAGUARD_OPENAI_MODEL") or "gpt-4o-mini"
        source = "env PHARMAGUARD_OPENAI_API_KEY"
        if not key:
            raise SystemExit(
                "PHARMAGUARD_OPENAI_API_KEY kosong. Isi di .env (lihat .env.example)."
            )
    else:  # pragma: no cover
        raise SystemExit(f"Provider tidak dikenal: {provider}")

    return ProviderConfig(provider, base.rstrip("/"), key, model, source)


class PrototypeProvider:
    """OpenAI-compatible chat client untuk Hermes / Gemini / provider lain."""

    def __init__(self, cfg: ProviderConfig, timeout: float = 120.0):
        self.cfg = cfg
        self.client = httpx.Client(
            base_url=cfg.base_url,
            timeout=timeout,
            headers={"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json"},
        )

    def _request(self, method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> httpx.Response:
        try:
            resp = self.client.request(method, path, json=payload)
            resp.raise_for_status()
            return resp
        except httpx.HTTPStatusError as exc:
            body = sanitize(exc.response.text, self.cfg.api_key)
            raise RuntimeError(f"HTTP {exc.response.status_code} di {path}: {body}") from exc
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Request gagal di {path}: {sanitize(str(exc), self.cfg.api_key)}") from exc

    def list_models(self) -> List[str]:
        data = self._request("GET", "/models").json()
        return [str(m.get("id")) for m in data.get("data", []) if m.get("id")]

    def chat(self, messages: List[Dict[str, str]], max_tokens: int, temperature: float = 0.2) -> Dict[str, Any]:
        payload = {
            "model": self.cfg.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        data = self._request("POST", "/chat/completions", payload=payload).json()
        choice = data.get("choices", [{}])[0]
        message = choice.get("message", {})
        return {
            "content": message.get("content") or "",
            "finish_reason": choice.get("finish_reason"),
            "usage": data.get("usage"),
        }

    def close(self) -> None:
        self.client.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Prototype LLM via Hermes proxy / Gemini / OpenAI-compatible")
    parser.add_argument("--provider", choices=["hermes", "gemini", "openai"], default="hermes")
    parser.add_argument("--model", help="Override model (tanpa harus mengubah .env)")
    parser.add_argument("--max-tokens", type=int, default=4000)
    parser.add_argument("--list-models", action="store_true")
    parser.add_argument("--ask", help="Pertanyaan untuk dikirim ke model")
    args = parser.parse_args()

    load_dotenv(os.environ.get("PHARMAGUARD_DOTENV") or (ROOT / ".env"))
    cfg = resolve(args.provider, args.model)

    print("=" * 64)
    print("PROTOTYPE LLM PROVIDER (kredensial tidak ditampilkan)")
    print("=" * 64)
    print("provider   :", cfg.name)
    print("base_url   :", cfg.base_url)
    print("model      :", cfg.model)
    print("key_source :", cfg.key_source)
    print("configured :", bool(cfg.api_key))

    prov = PrototypeProvider(cfg)
    try:
        if args.list_models:
            t0 = time.time()
            models = prov.list_models()
            print(f"models     : {len(models)} (latency {time.time()-t0:.2f}s)")
            print("first 15   :", models[:15])
            return 0

        question = args.ask or "Dalam satu kalimat, apa yang membuat bukti investigasi bisa dipercaya?"
        messages = [
            {"role": "system", "content": "Anda asisten investigasi GMP. Jawab singkat dan faktual."},
            {"role": "user", "content": question},
        ]
        t0 = time.time()
        result = prov.chat(messages, max_tokens=args.max_tokens)
        print(f"latency    : {time.time()-t0:.2f}s | finish={result['finish_reason']}")
        print("usage      :", result["usage"])
        print(" answer    :", result["content"][:1200] or "(kosong — coba naikkan --max-tokens)")
    finally:
        prov.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
