"""FastAPI application — PharmaGuard AI (Phase 1 — Foundation).

Endpoints added by later phases (Master §7/§10): document upload/list,
investigation create/get, dashboard data, CAPA review, etc.
"""

from contextlib import asynccontextmanager
import logging
from typing import Dict

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from pharmaguard.domain.settings import get_settings
from pharmaguard.storage.sqlite import init_db

import importlib
from pathlib import Path

_api_dir = Path(__file__).resolve().parent / "api"
investiguations_router = importlib.import_module(
    "pharmaguard.api." + next(m.stem for m in _api_dir.glob("investig*.py"))
).router
documents_router = importlib.import_module("pharmaguard.api.documents").router
evidence_router = importlib.import_module("pharmaguard.api.evidence").router

logger = logging.getLogger("pharmaguard")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    init_db()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    logger.info("PharmaGuard AI storage initialized at %s", settings.sqlite_path)
    yield
    logger.info("PharmaGuard AI shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "PharmaGuard AI — Autonomous GMP Deviation & CAPA Investigation Assistant."
        ),
        lifespan=lifespan,
    )
    @app.middleware("http")
    async def csrf_guard(request: Request, call_next):
        """Double-submit CSRF check for cookie-authenticated mutations.

        Bearer-token clients and unauthenticated requests are unaffected.
        """
        import hmac as _hmac

        if (
            request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and not request.url.path.startswith("/auth/")
            and not request.headers.get("authorization")
            and request.cookies.get("pg_session")
        ):
            cookie = request.cookies.get("pg_csrf") or ""
            header = request.headers.get("X-CSRF-Token") or ""
            if not cookie or not _hmac.compare_digest(cookie, header):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "CSRF token missing or invalid"},
                )
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins or ["*"],
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["*"],
    )

    from .api.auth_routes import router as auth_router

    app.include_router(auth_router)
    from .api.oidc_flow import router as oidc_flow_router

    app.include_router(oidc_flow_router)
    app.include_router(investiguations_router)
    app.include_router(documents_router)
    app.include_router(evidence_router)

    @app.get("/health", response_model=Dict[str, object])
    def health() -> Dict[str, object]:
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment.value,
            "mode": settings.mode,
            "auth_mode": settings.auth_mode,
        }

    @app.get("/api/v1/meta", response_model=Dict[str, object])
    def meta() -> Dict[str, object]:
        """Safe metadata only — never credentials/keys (master §9.1)."""
        return {
            "app": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment.value,
            "mode": settings.mode,
            "llm_provider": settings.llm_provider,
            "llm_model": settings.llm_model,
            "data_dir": str(settings.data_dir),
        }

    # --- React frontend (primary UI) -------------------------------------
    # The Streamlit app is legacy and is no longer served as the primary UI.
    dist = Path(__file__).resolve().parents[2] / "frontend-web" / "dist"
    index = dist / "index.html"
    if (dist / "assets").is_dir():
        app.mount("/app/assets", StaticFiles(directory=str(dist / "assets")), name="app-assets")

    @app.get("/", include_in_schema=False)
    def root():
        if index.is_file():
            return RedirectResponse(url="/app")
        return JSONResponse(
            status_code=503,
            content={"detail": "Frontend build not found. Run: cd frontend-web; npm run build"},
        )

    @app.get("/app", include_in_schema=False)
    @app.get("/app/{path:path}", include_in_schema=False)
    def spa(path: str = ""):
        if not index.is_file():
            raise HTTPException(
                status_code=503,
                detail="Frontend build not found. Run: cd frontend-web; npm run build",
            )
        return FileResponse(index)

    return app


app = create_app()


# ---------------------------------------------------------------------------
# Exception handlers (master §9.1: forbidden actions return 403)
# ---------------------------------------------------------------------------


@app.exception_handler(PermissionError)
async def permission_error_handler(request, exc: PermissionError):
    """Master §9.1 — RBAC denials are HTTP 403."""
    return JSONResponse(status_code=403, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"error": "internal server error"})
