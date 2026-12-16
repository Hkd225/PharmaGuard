"""Demo Center end-to-end through the dashboard (AppTest + live API)."""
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
    server = uvicorn.Server(uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="error"))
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


def _button(at: AppTest, label_part: str):
    for b in at.button:
        if label_part in b.label:
            return b
    raise AssertionError(f"button {label_part!r} not found: {[b.label for b in at.button]}")


def _run_demo(at: AppTest, demo_id: str) -> None:
    _button(at, demo_id).click().run()
    assert not at.exception, [str(e.value) for e in at.exception]


def test_demo_center_lists_presets(live_server):
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    at.sidebar.radio[0].set_value("Demo Center").run()
    assert not at.exception
    labels = [b.label for b in at.button]
    for demo in ("DEMO-01", "DEMO-02", "DEMO-03", "DEMO-04"):
        assert any(demo in label for label in labels), (demo, labels)


def test_demo_01_sufficient(live_server):
    at = AppTest.from_file(str(APP), default_timeout=240).run()
    at.sidebar.radio[0].set_value("Demo Center").run()
    _run_demo(at, "DEMO-01")
    assert any("Investigasi dibuat" in str(x.value) for x in at.success)
    assert str(at.session_state["inv_id"]).startswith("INV-")
    metrics = {m.label: m.value for m in at.metric}
    assert metrics.get("Evidence sufficiency") == "SUFFICIENT_EVIDENCE", metrics


def test_demo_02_insufficient(live_server):
    at = AppTest.from_file(str(APP), default_timeout=240).run()
    at.sidebar.radio[0].set_value("Demo Center").run()
    _run_demo(at, "DEMO-02")
    metrics = {m.label: m.value for m in at.metric}
    assert metrics.get("Evidence sufficiency") == "INSUFFICIENT_EVIDENCE", metrics


def test_demo_04_conflicting(live_server):
    at = AppTest.from_file(str(APP), default_timeout=240).run()
    at.sidebar.radio[0].set_value("Demo Center").run()
    _run_demo(at, "DEMO-04")
    metrics = {m.label: m.value for m in at.metric}
    assert metrics.get("Evidence sufficiency") == "INSUFFICIENT_EVIDENCE", metrics


def test_demo_03_normal_operation(live_server):
    at = AppTest.from_file(str(APP), default_timeout=240).run()
    at.sidebar.radio[0].set_value("Demo Center").run()
    _run_demo(at, "DEMO-03")
    metrics = {m.label: m.value for m in at.metric}
    assert metrics.get("Evidence sufficiency") == "NO_DEVIATION_DETECTED", metrics
