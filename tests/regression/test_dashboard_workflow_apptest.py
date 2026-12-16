"""Full investigation workflow driven through the dashboard (AppTest) + live API."""
from __future__ import annotations

import io
import socket
import threading
import time
from pathlib import Path

import fitz
import httpx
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
    url = f"http://127.0.0.1:{port}"
    monkeypatch.setenv("PHARMAGUARD_API_URL", url)
    yield url
    server.should_exit = True
    thread.join(timeout=5)


def _pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


def _upload(api: str, name: str, text: str) -> str:
    r = httpx.post(
        api + "/documents",
        files={"file": (name, _pdf(text), "application/pdf")},
        headers={"X-Actor-Id": "qa-investigator@company.local", "X-Actor-Role": "qa_investigator"},
        timeout=60,
    )
    assert r.status_code == 200, r.text
    return r.json()["document_id"]


def _inv_status(api: str, inv_id: str) -> str:
    r = httpx.get(
        api + f"/investigments/{inv_id}",
        headers={"X-Actor-Id": "qa-investigator@company.local", "X-Actor-Role": "qa_auditor"},
        timeout=60,
    )
    assert r.status_code == 200, r.text
    return r.json()["status"]


def _button(at: AppTest, label_part: str):
    for b in at.button:
        if label_part in b.label:
            return b
    raise AssertionError(
        f"button {label_part!r} not found; available: {[b.label for b in at.button]}; "
        f"errors: {[str(e.value) for e in at.error]}; "
        f"warnings: {[str(w.value) for w in at.warning]}"
    )


def test_full_workflow_through_ui(live_server):
    api = live_server
    sop = _upload(api, "SOP-ENV-001.pdf",
                  "SOP-ENV-001: verify room temperature log before batch release. Campaign C42.")
    dev = _upload(api, "DEV-2026-001.pdf",
                  "Deviation: sensor T-101 reported 28.4 C at 2026-11-02 10:05:00 during "
                  "Campaign C42 at EQ-01; Batch B-42. Limit is 25.0 C.")

    at = AppTest.from_file(str(APP), default_timeout=240).run()
    at.sidebar.radio[0].set_value("Investigasi").run()

    at.text_input[0].set_value("Deviasi suhu - alur UI penuh")
    at.text_area[0].set_value(
        "Deviation: T-101 reported 28.4 C at 2026-11-02 10:05:00; limit 25.0 C.")
    at.multiselect[0].select(sop)
    at.multiselect[0].select(dev)
    at.checkbox[0].set_value(True)
    _button(at, "Buat investigasi").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    inv_id = at.session_state["inv_id"]
    assert str(inv_id).startswith("INV-")
    at.run()  # workspace is rendered on the next rerun after creation
    assert not at.exception, [str(e.value) for e in at.exception]

    # Run all nine stages from the UI, one by one.
    for step in range(9):
        _button(at, "Jalankan tahap berikutnya").click().run()
        assert not at.exception, (step, [str(e.value) for e in at.exception])
    assert _inv_status(api, inv_id) == "report_generation"

    # Human review: investigator submits, then qa_approver decides.
    at.sidebar.radio[0].set_value("Quality Review").run()
    at.selectbox[0].set_value(inv_id).run()
    _button(at, "Ajukan untuk review").click().run()
    assert _inv_status(api, inv_id) == "human_review"

    at.sidebar.selectbox[0].set_value("qa_approver").run()
    at.selectbox[0].set_value(inv_id).run()
    at.checkbox[0].set_value(True).run()
    _button(at, "Setujui").click().run()
    assert _inv_status(api, inv_id) == "approved"

    at.checkbox[0].set_value(True).run()
    _button(at, "Tutup").click().run()
    assert _inv_status(api, inv_id) == "closed"


def test_ai_approval_blocked_through_api(live_server):
    """UI never offers AI approval; API rejects system role with 403 anyway."""
    api = live_server
    r = httpx.post(api + "/investigments", json={
        "title": "AI approval guard", "description": "synthetic", "priority": 3},
        headers={"X-Actor-Id": "qa-investigator@company.local", "X-Actor-Role": "qa_investigator"},
        timeout=60)
    inv_id = r.json()["investigation_id"]
    r = httpx.post(api + f"/investigments/{inv_id}/approve",
                   headers={"X-Actor-Id": "agent", "X-Actor-Role": "system"}, timeout=60)
    assert r.status_code == 403
    assert _inv_status(api, inv_id) == "created"
