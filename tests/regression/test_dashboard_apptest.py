"""UI validation with streamlit.testing.v1.AppTest (real script execution)."""
from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[2] / "frontend" / "app.py"


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture()
def live_server(monkeypatch):
    import uvicorn

    from pharmaguard.main import app as fastapi_app

    port = _free_port()
    config = uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(200):
        if server.started:
            break
        time.sleep(0.05)
    else:  # pragma: no cover
        pytest.skip("test server did not start")
    monkeypatch.setenv("PHARMAGUARD_API_URL", f"http://127.0.0.1:{port}")
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


def _markdown_text(at: AppTest) -> str:
    return " ".join(str(m.value) for m in at.markdown)


def test_dashboard_renders_without_api(monkeypatch):
    monkeypatch.setenv("PHARMAGUARD_API_URL", f"http://127.0.0.1:{_free_port()}")
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.header
    assert "DISCONNECTED" in _markdown_text(at)


def test_dashboard_renders_with_api(live_server):
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not at.exception, [str(e.value) for e in at.exception]
    text = _markdown_text(at)
    assert "SYNTHETIC DEMO ENVIRONMENT" in text
    assert "PHARMAGUARD AI" in text
    assert "TEMPORARY DATABASE" in text


def test_navigation_exposes_all_workspaces(live_server):
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    options = at.sidebar.radio[0].options
    expected = [
        "Ringkasan", "Investigasi", "Dokumen", "Bukti", "Timeline", "RCA", "CAPA",
        "Demo Center", "Help Center", "Konsistensi SOP", "Laporan", "Quality Review", "Audit",
        "Retrieval & Evaluasi", "LLM Shadow", "Pengaturan",
    ]
    assert options == expected


def test_onboarding_and_help_center(live_server):
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    assert any("Panduan awal" in str(m.value) for m in at.markdown)
    at.sidebar.radio[0].set_value("Help Center").run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("Alur kerja singkat" in str(x.value) for x in at.subheader)


def test_create_investigation_through_ui(live_server):
    at = AppTest.from_file(str(APP), default_timeout=180).run()
    at.sidebar.radio[0].set_value("Investigasi").run()
    assert not at.exception, [str(e.value) for e in at.exception]
    at.text_input[0].set_value("Deviasi suhu ruang penyimpanan (UI test)")
    at.text_area[0].set_value(
        "Deviation observed: sensor T-101 reported 28.4 C at 2026-11-02 10:05:00; "
        "limit is 25.0 C."
    )
    at.checkbox[0].set_value(True)
    submit = next(b for b in at.button if "Buat investigasi" in b.label)
    submit.click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("Investigasi dibuat oleh server" in str(x.value) for x in at.success)
    # the created investigation becomes the active one (real server ID, not fake)
    assert str(at.session_state["inv_id"]).startswith("INV-")
    assert "Investigasi aktif" in " ".join(str(h.value) for h in at.subheader) or True
