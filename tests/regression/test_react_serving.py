"""FastAPI serves the built React SPA and keeps API routes authoritative."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pharmaguard.main import app

DIST = Path(__file__).resolve().parents[2] / "frontend-web" / "dist"
HAS_BUILD = (DIST / "index.html").is_file()


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_api_routes_are_not_shadowed_by_spa(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/v1/meta").status_code == 200
    r = client.get("/investigments")
    assert r.status_code == 200 and isinstance(r.json(), list)
    assert client.get("/openapi.json").status_code == 200


@pytest.mark.skipif(not HAS_BUILD, reason="frontend not built (run: cd frontend-web; npm run build)")
def test_root_redirects_to_react_app(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert r.headers["location"] == "/app"


@pytest.mark.skipif(not HAS_BUILD, reason="frontend not built (run: cd frontend-web; npm run build)")
def test_spa_shell_and_deep_links(client):
    r = client.get("/app")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert 'id="root"' in r.text
    # A deep route must return the shell for client-side routing.
    deep = client.get("/app/investigations/INV-TEST")
    assert deep.status_code == 200 and 'id="root"' in deep.text


@pytest.mark.skipif(not HAS_BUILD, reason="frontend not built (run: cd frontend-web; npm run build)")
def test_hashed_assets_are_served(client):
    assets = sorted((DIST / "assets").glob("*.js"))
    assert assets, "build must contain a JS asset"
    r = client.get(f"/app/assets/{assets[0].name}")
    assert r.status_code == 200
    assert "javascript" in r.headers["content-type"]
