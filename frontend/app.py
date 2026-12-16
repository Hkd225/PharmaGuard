"""LEGACY - superseded by frontend-web (React), served by FastAPI at /app.

Kept for rollback reference and for the existing AppTest contract tests.
The launcher no longer starts Streamlit.

PharmaGuard AI - Streamlit investigation workspace.

Indonesian-first UX for the synthetic GMP investigation PoC.

The UI is a thin, permission-aware client: every read/write goes through the
FastAPI backend (`ApiClient`); it never touches the database directly.

Run:  python -m streamlit run frontend\\app.py
"""
from __future__ import annotations

import html
import os
import time
from typing import Any, Dict, List, Optional

import streamlit as st

from pharmaguard import api as pharmaguard_api


def _router_named(substring: str):
    for name in dir(pharmaguard_api):
        if substring in name and name.endswith("router"):
            return getattr(pharmaguard_api, name)
    raise AssertionError(f"no router containing {substring!r}")


from pharmaguard.api.client import ApiClient  # noqa: E402

st.set_page_config(
    page_title="PharmaGuard AI - Investigation Workspace",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

API_URL = os.environ.get("PHARMAGUARD_API_URL", "http://127.0.0.1:8000")
ALLOWED_UPLOAD_TYPES = [".pdf", ".docx", ".csv", ".txt"]
MAX_UPLOAD_MB = 50
PRODUCTION_MARKER = "pharmaguard-ai/data"

INV_ROUTER = _router_named("invest")
DOC_ROUTER = _router_named("documents")
EVID_ROUTER = _router_named("evidence")

ROLE_LABELS = {
    "qa_investigator": "QA Investigator",
    "qa_reviewer": "QA Reviewer",
    "qa_approver": "QA Approver",
    "qa_auditor": "QA Auditor",
    "it_admin": "IT Admin",
    "system": "System / AI",
}

for _key, _default in {
    "inv_id": None,
    "actor_role": "qa_investigator",
    "actor_id": "qa-investigator@company.local",
    "last_create_sig": None,
    "last_create_at": 0.0,
}.items():
    st.session_state.setdefault(_key, _default)

# ---------------------------------------------------------------------------
# Design system
# ---------------------------------------------------------------------------

CSS = """
<style>
:root {
  --pg-border: #e3e6ea;
  --pg-muted: #5b6672;
  --pg-bg: #ffffff;
}
.block-container { padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1500px; }
h1, h2, h3 { letter-spacing: -0.01em; }
.pg-app-title { font-size: 1.55rem; font-weight: 700; margin: 0; }
.pg-app-sub { color: var(--pg-muted); font-size: 0.85rem; margin-top: 2px; }
.pg-badge {
  display: inline-block; padding: 1px 9px; border-radius: 999px;
  font-size: 0.72rem; font-weight: 600; letter-spacing: 0.02em;
  border: 1px solid; white-space: nowrap; margin-right: 4px;
}
.pg-badge.ok    { color: #146c2e; border-color: #146c2e; background: #eaf7ee; }
.pg-badge.warn  { color: #8a5a00; border-color: #8a5a00; background: #fff6e0; }
.pg-badge.err   { color: #a1231f; border-color: #a1231f; background: #fdeceb; }
.pg-badge.muted { color: #5b6672; border-color: #9aa4ae; background: #f3f5f7; }
.pg-badge.info  { color: #14508a; border-color: #14508a; background: #eaf2fb; }
.pg-card {
  border: 1px solid var(--pg-border); border-radius: 10px;
  padding: 12px 14px; margin: 6px 0 10px 0; background: var(--pg-bg);
}
.pg-kv { font-size: 0.85rem; color: var(--pg-muted); }
.pg-kv b { color: #1d242b; }
.pg-banner {
  border-radius: 8px; padding: 8px 12px; font-size: 0.85rem;
  margin-bottom: 10px; border: 1px solid;
}
.pg-banner.warn { background: #fff6e0; border-color: #d9a600; color: #5d4300; }
.pg-banner.err  { background: #fdeceb; border-color: #b3261e; color: #6d120e; }
.pg-banner.ok   { background: #eaf7ee; border-color: #146c2e; color: #0d441d; }
.pg-mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.8rem; }
hr { margin: 0.6rem 0 1rem 0; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Global state: client, API health, environment
# ---------------------------------------------------------------------------

if st.session_state.get("goto"):
    st.session_state["nav_page"] = st.session_state.pop("goto")

with st.sidebar:
    st.markdown("### PHARMAGUARD AI")
    st.caption("GMP Investigation Assistant - PoC sintetis")
    page = st.radio(
        "Navigasi",
        [
            "Ringkasan", "Investigasi", "Dokumen", "Bukti", "Timeline", "RCA", "CAPA",
            "Demo Center", "Help Center", "Konsistensi SOP", "Laporan", "Quality Review", "Audit",
            "Retrieval & Evaluasi", "LLM Shadow", "Pengaturan",
        ],
        label_visibility="collapsed",
        key="nav_page",
    )
    st.divider()
    st.markdown("**Identitas demo**")
    st.caption(
        "Prototipe: pilihan ini hanya mengirim identitas ke API. Backend "
        "(RBAC, ownership, human-only approval) tetap menjadi otoritas."
    )
    st.session_state["actor_role"] = st.selectbox(
        "Role", list(ROLE_LABELS), index=list(ROLE_LABELS).index(st.session_state["actor_role"]),
        format_func=lambda r: ROLE_LABELS.get(r, r),
    )
    st.session_state["actor_id"] = st.text_input("Actor ID", st.session_state["actor_id"])
    st.divider()
    st.caption(f"API: {API_URL}")

client = ApiClient(
    base_url=API_URL,
    actor_id=st.session_state["actor_id"],
    actor_role=st.session_state["actor_role"],
)

API: Dict[str, Any] = {"ok": False, "error": None, "meta": None}
try:
    API["meta"] = client.get("/api/v1/meta")
    API["ok"] = True
except Exception as exc:  # connection refused, timeout, HTTP error
    API["error"] = str(exc)[:300]

META: Dict[str, Any] = API["meta"] or {}
DATA_DIR = str(META.get("data_dir") or "")
IS_PRODUCTION = PRODUCTION_MARKER in DATA_DIR.replace("\\", "/").lower()
ACTIONS_ALLOWED = (not IS_PRODUCTION) and API["ok"]
ENVIRONMENT = str(META.get("environment") or "unknown")
MODE = str(META.get("mode") or "demo").lower()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _find(router, method: str, fragment: str):
    cands = [
        r for r in router.routes
        if fragment in getattr(r, "path", "") and method in getattr(r, "methods", set())
    ]
    if not cands:
        return None
    for r in cands:
        if getattr(r, "path", "").endswith(fragment):
            return r
    return cands[0]


def _with(path: Optional[str], **params) -> Optional[str]:
    if path is None:
        return None
    for k, v in params.items():
        path = path.replace("{" + k + "}", str(v))
    return path


def get_or_none(router, fragment: str, **params):
    route = _find(router, "GET", fragment)
    if route is None:
        return None
    try:
        return client.get(_with(route.path, **params))
    except Exception:
        return None


def post(router, fragment: str, **params):
    """POST and return (result, error)."""
    route = _find(router, "POST", fragment)
    if route is None:
        return None, "Route tidak tersedia."
    try:
        return client.post(_with(route.path, **params)), None
    except Exception as exc:
        return None, str(exc)[:400]


def post_json(router, fragment: str, body: Dict[str, Any], **params):
    """POST with a JSON body; returns (result, error)."""
    route = _find(router, "POST", fragment)
    if route is None:
        return None, "Route tidak tersedia."
    try:
        return client.post(_with(route.path, **params), body), None
    except Exception as exc:
        return None, str(exc)[:400]


def ts(epoch: Optional[int]) -> str:
    if not epoch:
        return "tidak tersedia"
    return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(epoch))


def badge(label: Any) -> str:
    text = str(label or "-").upper()
    ok = {"COMPLETED", "PASS", "PASSED", "APPROVED", "CLOSED", "READY", "SUFFICIENT_EVIDENCE",
          "VERIFIED", "CONSISTENT", "OK", "SELESAI", "LULUS", "DISETUJUI", "DITUTUP"}
    warn = {"RUNNING", "PENDING", "PROPOSED", "CANDIDATE", "NEEDS HUMAN REVIEW",
            "INSUFFICIENT_EVIDENCE", "NO_DEVIATION_DETECTED", "POTENTIAL_CONFLICT",
            "DRAFT", "HUMAN_REVIEW", "PARTIAL", "INSUFFICIENT_INFORMATION", "WARNING",
            "SIAP DIJALANKAN", "MENUNGGU", "USULAN", "KANDIDAT", "DRAF",
            "BUKTI BELUM MENCUKUPI", "TIDAK DITEMUKAN PENYIMPANGAN"}
    err = {"FAILED", "FAIL", "REJECTED", "ERROR", "BLOCKED", "CONFLICT", "DISCONNECTED",
           "GAGAL", "DITOLAK", "KONFLIK", "TERPUTUS"}
    if text in ok:
        cls = "ok"
    elif text in warn:
        cls = "warn"
    elif text in err:
        cls = "err"
    elif text in {"NOT RUN", "NOT_MEASURED", "NOT MEASURED", "UNKNOWN", "N/A", "ABSENT",
                   "BELUM DIJALANKAN"}:
        cls = "muted"
    else:
        cls = "info"
    return f'<span class="pg-badge {cls}">{html.escape(text)}</span>'


def md_badge(label: Any) -> None:
    st.markdown(badge(label), unsafe_allow_html=True)


def kv(label: str, value: Any) -> None:
    st.markdown(
        f'<div class="pg-kv"><b>{html.escape(str(label))}</b>: '
        f"{html.escape(str(value if value not in (None, '', []) else 'tidak tersedia'))}</div>",
        unsafe_allow_html=True,
    )


def card_open() -> None:
    st.markdown('<div class="pg-card">', unsafe_allow_html=True)


def card_close() -> None:
    st.markdown("</div>", unsafe_allow_html=True)


def api_error(exc_text: Optional[str]) -> None:
    st.error(f"Permintaan gagal: {exc_text or 'tidak diketahui'}")


def help_popover(title: str, body: str) -> None:
    with st.popover("Bantuan"):
        st.markdown(f"**{title}**")
        st.write(body)


ONBOARDING_STEPS = [
    ("Selamat datang di PharmaGuard AI",
     "PharmaGuard membantu tim Quality menyiapkan investigasi penyimpangan GMP: "
     "mengumpulkan bukti, menyusun kronologi, mengusulkan hipotesis dan tindakan, "
     "lalu menulis draf laporan."),
    ("Yang boleh dan tidak boleh dilakukan AI",
     "AI hanya menganalisis dan mengusulkan. AI tidak dapat menyetujui deviasi, "
     "menutup CAPA, atau mengotorisasi produksi. Keputusan selalu milik manusia berwenang."),
    ("Langkah pertama",
     "Buka Demo Center dan jalankan DEMO-01 untuk melihat satu investigasi lengkap, "
     "atau buat investigasi baru dari halaman Investigasi."),
    ("Membaca hasil",
     "Status bukti ada tiga: Bukti mencukupi, Bukti belum mencukupi, atau Tidak ditemukan "
     "penyimpangan. Hipotesis berstatus kandidat dan CAPA berstatus usulan sampai disetujui "
     "manusia."),
    ("Mencari bantuan",
     "Setiap halaman memiliki tautan Bantuan, dan Help Center berisi penjelasan istilah. "
     "Panduan lengkap ada di docs/USER_GUIDE.md."),
]


def render_onboarding() -> None:
    st.session_state.setdefault("ob_step", 0)
    st.session_state.setdefault("ob_done", False)
    if st.session_state["ob_done"]:
        if st.button("Ulangi tutorial singkat", key="ob_restart"):
            st.session_state["ob_done"] = False
            st.session_state["ob_step"] = 0
            st.rerun()
        return
    step = int(st.session_state["ob_step"])
    title, body = ONBOARDING_STEPS[step]
    with st.container(border=True):
        st.markdown(f"**Panduan awal ({step + 1}/{len(ONBOARDING_STEPS)}) - {title}**")
        st.write(body)
        c1, c2, _c3 = st.columns([1, 1, 4])
        if step < len(ONBOARDING_STEPS) - 1:
            if c1.button("Lanjut", key="ob_next", type="primary"):
                st.session_state["ob_step"] = step + 1
                st.rerun()
        else:
            if c1.button("Selesai", key="ob_finish", type="primary"):
                st.session_state["ob_done"] = True
                st.rerun()
        if c2.button("Lewati", key="ob_skip"):
            st.session_state["ob_done"] = True
            st.rerun()


def require_api() -> bool:
    if not API["ok"]:
        st.warning(
            "API tidak terhubung. Jalankan API PharmaGuard di "
            f"`{API_URL}` lalu muat ulang halaman. Detail: {API['error']}"
        )
        return False
    return True


def require_investigation() -> Optional[str]:
    if not require_api():
        return None
    inv_id = st.session_state.get("inv_id")
    if not inv_id:
        st.info(
            "Pilih investigasi aktif di halaman **Investigasi** (atau buat baru) "
            "untuk membuka bagian ini."
        )
        return None
    return inv_id


def load_artifacts(inv_id: str) -> Optional[Dict[str, Any]]:
    route = _find(INV_ROUTER, "GET", "artifacts")
    if route is None:
        return None
    try:
        return client.get(_with(route.path, investigation_id=inv_id))
    except Exception as exc:
        st.error(f"Gagal memuat investigasi {inv_id}: {str(exc)[:300]}")
        return None


def load_evidence(inv_id: str) -> List[Dict[str, Any]]:
    return get_or_none(EVID_ROUTER, "", investigation_id=inv_id, limit=2000) or []


def agent_outputs(artifacts: Dict[str, Any]) -> List[Dict[str, Any]]:
    return (artifacts.get("investigation", {}) or {}).get("agent_outputs", []) or []


def last_output(artifacts: Dict[str, Any], output_type: str) -> Optional[Dict[str, Any]]:
    for out in reversed(agent_outputs(artifacts)):
        if out.get("output_type") == output_type:
            return out
    return None


# ---------------------------------------------------------------------------
# Pipeline definition
# ---------------------------------------------------------------------------

STATE_ORDER = [
    "created", "document_collection", "document_processing", "retrieval",
    "historical_analysis", "timeline_reconstruction", "root_cause_analysis",
    "evidence_verification", "capa_recommendation", "sop_consistency_check",
    "report_generation", "human_review", "approved", "closed",
]

STAGES = [
    {"n": 1, "frag": "run-analysis", "label": "Document Processing", "to": "document_processing",
     "agent": "document_analysis_agent",
     "friendly": "Memeriksa dokumen",
     "desc": "Menganalisis dokumen terkait: timestamp, equipment, batch, referensi SOP."},
    {"n": 2, "frag": "run-retrieval", "friendly": "Mencari bukti terkait", "label": "Retrieval", "to": "retrieval",
     "agent": "retrieval_stage",
     "desc": "Mengambil potongan relevan dan mencatat evidence EV-*."},
    {"n": 3, "frag": "run-historical", "friendly": "Membandingkan kejadian sebelumnya", "label": "Historical Analysis", "to": "historical_analysis",
     "agent": "historical_investigation_agent",
     "desc": "Membandingkan dengan insiden historis (kemiripan, bukan kausalitas)."},
    {"n": 4, "frag": "run-timeline", "friendly": "Menyusun kronologi kejadian", "label": "Timeline Reconstruction", "to": "timeline_reconstruction",
     "agent": "timeline_reconstruction_agent",
     "desc": "Menyusun kronologi dan mendeteksi konflik timestamp."},
    {"n": 5, "frag": "run-rca", "friendly": "Menganalisis akar penyebab", "label": "Root Cause Analysis", "to": "root_cause_analysis",
     "agent": "root_cause_analysis_agent",
     "desc": "Menilai kecukupan bukti lalu membuat hipotesis kandidat."},
    {"n": 6, "frag": "run-verify", "friendly": "Memverifikasi bukti", "label": "Evidence Verification", "to": "evidence_verification",
     "agent": "verification_stage",
     "desc": "Memeriksa keberadaan dan kecocokan evidence dengan sumbernya."},
    {"n": 7, "frag": "run-capa", "friendly": "Menyusun rekomendasi tindakan", "label": "CAPA Recommendation", "to": "capa_recommendation",
     "agent": "capa_recommendation_agent",
     "desc": "Mengusulkan containment / corrective / preventive (PROPOSED)."},
    {"n": 8, "frag": "run-sop-consistency", "friendly": "Memeriksa kesesuaian SOP", "label": "SOP Consistency", "to": "sop_consistency_check",
     "agent": "sop_consistency_agent",
     "desc": "Membandingkan rekomendasi dengan SOP yang sudah approved."},
    {"n": 9, "frag": "run-report", "friendly": "Menyusun draf laporan", "label": "Report Generation", "to": "report_generation",
     "agent": "report_generation_agent",
     "desc": "Menyusun draf laporan investigasi."},
]


STATE_LABEL = {
    "COMPLETED": "Selesai",
    "READY": "Siap dijalankan",
    "FAILED": "Gagal",
    "NOT RUN": "Belum dijalankan",
}


def stage_state(stage: Dict[str, Any], inv: Dict[str, Any], outputs: List[Dict[str, Any]]) -> str:
    status = (inv or {}).get("status")
    completed = any(
        o.get("agent_id") == stage["agent"] and o.get("status") == "completed"
        for o in outputs
    )
    if completed:
        return "COMPLETED"
    if status not in STATE_ORDER:
        return "NOT RUN"
    current = STATE_ORDER.index(status)
    target = STATE_ORDER.index(stage["to"])
    if target <= current:
        return "FAILED"
    if target == current + 1:
        return "READY"
    return "NOT RUN"


# ---------------------------------------------------------------------------
# Header + environment
# ---------------------------------------------------------------------------

api_badge = badge("READY") if API["ok"] else badge("DISCONNECTED")
inv_current = st.session_state.get("inv_id") or "-"
st.markdown(
    "<div style='display:flex;justify-content:space-between;align-items:flex-start;gap:12px'>"
    "<div><div class='pg-app-title'>PHARMAGUARD AI</div>"
    "<div class='pg-app-sub'>Asisten Investigasi Penyimpangan GMP - prototipe sintetis</div></div>"
    f"<div>{api_badge}{badge('MODE ' + MODE.upper())}{badge('ENV ' + ENVIRONMENT.upper())}</div></div>",
    unsafe_allow_html=True,
)
st.markdown(
    f"<div class='pg-kv' style='margin-top:6px'>Investigasi aktif: <b>{html.escape(str(inv_current))}</b>"
    f" &nbsp;|&nbsp; User: <b>{html.escape(st.session_state['actor_id'])}</b>"
    f" &nbsp;|&nbsp; Role: <b>{html.escape(ROLE_LABELS.get(st.session_state['actor_role'], st.session_state['actor_role']))}</b>"
    f" &nbsp;|&nbsp; Diperbarui: <b>{time.strftime('%H:%M:%S')}</b></div>",
    unsafe_allow_html=True,
)
st.write("")

if not API["ok"]:
    st.markdown(
        "<div class='pg-banner err'>API DISCONNECTED - data tidak dapat dimuat. "
        "Pastikan FastAPI berjalan di " + html.escape(API_URL) + ".</div>",
        unsafe_allow_html=True,
    )
elif IS_PRODUCTION:
    st.markdown(
        "<div class='pg-banner err'>PRODUCTION DATABASE TERDETEKSI - operasi tulis diblokir "
        "pada mode demo. Tidak ada perpindahan otomatis ke production.</div>",
        unsafe_allow_html=True,
    )
elif MODE == "pilot":
    st.markdown(
        "<div class='pg-banner warn'>PILOT ENVIRONMENT - PERSISTENT DATABASE - NOT GMP PRODUCTION"
        f"<br><span style='font-size:0.78rem'>Database: {html.escape(DATA_DIR or 'tidak diketahui')}"
        " &nbsp;|&nbsp; Koneksi production: <b>TIDAK</b>"
        " &nbsp;|&nbsp; Klasifikasi data: <b>sesuai kebijakan pilot (saat ini sintetis)</b></span></div>",
        unsafe_allow_html=True,
    )
else:
    st.markdown(
        "<div class='pg-banner warn'>SYNTHETIC DEMO ENVIRONMENT - TEMPORARY DATABASE - NOT PRODUCTION"
        f"<br><span style='font-size:0.78rem'>Database: {html.escape(DATA_DIR or 'tidak diketahui')}"
        " &nbsp;|&nbsp; Koneksi production: <b>TIDAK</b>"
        " &nbsp;|&nbsp; Klasifikasi data: <b>SYNTHETIC / FICTIONAL</b></span></div>",
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Shared data for the current investigation
# ---------------------------------------------------------------------------

CURRENT_ID: Optional[str] = st.session_state.get("inv_id")
ARTIFACTS: Dict[str, Any] = {}
EVIDENCE: List[Dict[str, Any]] = []
INV: Dict[str, Any] = {}
OUTPUTS: List[Dict[str, Any]] = []

if CURRENT_ID and API["ok"]:
    _loaded = load_artifacts(CURRENT_ID)
    if _loaded is not None:
        ARTIFACTS = _loaded
        INV = ARTIFACTS.get("investigation", {}) or {}
        OUTPUTS = agent_outputs(ARTIFACTS)
        EVIDENCE = load_evidence(CURRENT_ID)
    else:
        st.session_state["inv_id"] = None
        CURRENT_ID = None

EVID_BY_ID = {e.get("evidence_id"): e for e in EVIDENCE}


def gate_summary() -> Optional[Dict[str, Any]]:
    out = last_output(ARTIFACTS, "root_cause_hypotheses")
    return (out or {}).get("data") if out else None


def render_gate(compact: bool = False) -> None:
    data = gate_summary()
    if not data:
        st.info("Belum ada keputusan gate. Jalankan Root Cause Analysis.")
        return
    decision = data.get("evidence_sufficiency", "?")
    if decision == "SUFFICIENT_EVIDENCE":
        st.success(f"Evidence Sufficiency: {decision} - analisis kausal diizinkan.")
    elif decision == "NO_DEVIATION_DETECTED":
        st.info(
            f"Evidence Sufficiency: {decision} - tidak ada indikator penyimpangan "
            "pada cakupan yang diperiksa; RCA/CAPA tidak dibuat."
        )
    else:
        st.warning(f"Evidence Sufficiency: {decision} - bukti belum cukup; RCA/CAPA ditahan.")
    _plain = {
        "SUFFICIENT_EVIDENCE": (
            "Bukti mencukupi untuk dianalisis: ditemukan indikator penyimpangan "
            "yang didukung bukti terukur dan dapat ditelusuri."
        ),
        "NO_DEVIATION_DETECTED": (
            "Tidak ditemukan penyimpangan berdasarkan bukti yang tersedia dan "
            "cakupan monitoring yang diperiksa. Ini bukan jaminan bahwa tidak ada "
            "masalah di luar cakupan data."
        ),
        "INSUFFICIENT_EVIDENCE": (
            "Bukti belum mencukupi untuk menyimpulkan secara bertanggung jawab. "
            "Sistem sengaja tidak menebak akar penyebab. Lengkapi bukti yang kurang "
            "lalu jalankan ulang analisis."
        ),
    }.get(decision)
    if _plain:
        st.write(_plain)
    if data.get("reasoning"):
        with st.expander("Alasan teknis gate"):
            st.caption(data["reasoning"][:800])
    if data.get("missing_information"):
        with st.expander("Informasi yang masih kurang"):
            for item in data["missing_information"]:
                st.write(f"- {item}")
    if data.get("material_conflicts"):
        st.error("Konflik material: " + "; ".join(data["material_conflicts"][:5]))


# ===========================================================================
# Page: Ringkasan
# ===========================================================================

def page_overview() -> None:
    st.header("Ringkasan Workspace")
    if not require_api():
        return
    render_onboarding()
    q1, q2, q3, q4 = st.columns(4)
    for col, label, target in (
        (q1, "Buat investigasi", "Investigasi"),
        (q2, "Buka Demo Center", "Demo Center"),
        (q3, "Panduan pengguna", "Help Center"),
        (q4, "Antrian review", "Quality Review"),
    ):
        if col.button(label, key=f"quick_{target}"):
            st.session_state["goto"] = target
            st.rerun()
    investigations = get_or_none(INV_ROUTER, INV_ROUTER.prefix) or []
    pending = get_or_none(INV_ROUTER, "pending-reviews") or []
    incomplete = get_or_none(INV_ROUTER, "incomplete") or []
    documents = get_or_none(DOC_ROUTER, "") or []
    terminal = {"approved", "rejected", "closed", "aborted", "insufficient_evidence",
                "verification_failed", "needs_more_information"}
    active = [i for i in investigations if i.get("status") not in terminal]
    needs_info = [i for i in investigations if i.get("status") in
                  {"insufficient_evidence", "needs_more_information", "verification_failed"}]

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Investigasi aktif", len(active))
    c2.metric("Menunggu review manusia", len(pending))
    c3.metric("Belum selesai", len(incomplete))
    c4.metric("Perlu informasi", len(needs_info))
    c5.metric("Dokumen", len(documents))

    st.subheader("Daftar investigasi")
    if not investigations:
        st.info("Belum ada investigasi. Buat yang pertama di halaman Investigasi.")
        return
    rows = [{
        "ID": i.get("investigation_id"),
        "Status": i.get("status"),
        "Prioritas": i.get("priority"),
        "Judul": i.get("title"),
        "Pemilik": i.get("owner_actor_id") or "tidak tercatat",
        "Dokumen": len(i.get("document_ids") or []),
        "Diperbarui": ts(i.get("updated_at")),
    } for i in investigations]
    st.dataframe(rows, width="stretch", hide_index=True)

    open_id = st.selectbox(
        "Buka investigasi",
        [i.get("investigation_id") for i in investigations],
        index=None,
        placeholder="Pilih ID investigasi...",
    )
    if open_id and st.button("Buka investigasi ini", type="primary"):
        st.session_state["inv_id"] = open_id
        st.success(f"Investigasi aktif: {open_id}")
        st.rerun()

    with st.expander("Investigasi yang belum selesai"):
        for i in incomplete:
            st.write(f"- {i.get('investigation_id')} - {i.get('status')}: {i.get('title')}")


# ===========================================================================
# Page: Investigasi
# ===========================================================================

def _create_investigation(documents: List[Dict[str, Any]]) -> None:
    st.subheader("Buat investigasi")
    if not ACTIONS_ALLOWED:
        st.error("Operasi tulis diblokir (API mati atau database production terdeteksi).")
        return
    all_invs = get_or_none(INV_ROUTER, INV_ROUTER.prefix) or []
    with st.form("create_investigation"):
        title = st.text_input("Judul investigasi *")
        description = st.text_area("Deskripsi deviasi *", height=120)
        priority = st.slider("Prioritas (1 rendah - 5 kritis)", 1, 5, 3)
        doc_options = {d.get("document_id"): f"{d.get('name')} [{d.get('doc_type')}]"
                       for d in documents}
        selected_docs = st.multiselect("Dokumen terkait", list(doc_options),
                                       format_func=lambda x: doc_options.get(x, x))
        batch_text = st.text_input("Batch ID (pisahkan koma)")
        eq_text = st.text_input("Equipment ID (pisahkan koma)")
        confirmed = st.checkbox("Saya sudah memeriksa data di atas.")
        submitted = st.form_submit_button("Buat investigasi", type="primary")

    if not submitted:
        return
    errors = []
    if not title.strip():
        errors.append("Judul wajib diisi.")
    if not description.strip():
        errors.append("Deskripsi deviasi wajib diisi.")
    if not confirmed:
        errors.append("Konfirmasi pemeriksaan data diperlukan.")
    dup = [i for i in all_invs
           if (i.get("title") or "").strip().lower() == title.strip().lower()
           and i.get("status") not in {"rejected", "closed", "aborted"}]
    if dup:
        st.warning(f"Judul serupa sudah ada: {', '.join(d.get('investigation_id') for d in dup[:3])}. "
                   "Pastikan ini bukan duplikasi.")
    if errors:
        for e in errors:
            st.error(e)
        return
    signature = f"{title.strip()}|{description.strip()[:200]}|{priority}"
    now = time.time()
    if (st.session_state["last_create_sig"] == signature
            and now - st.session_state["last_create_at"] < 60):
        st.info("Permintaan identik baru saja dikirim - menunggu untuk mencegah duplikasi.")
        return
    try:
        created = client.post(_find(INV_ROUTER, "POST", "").path, {
            "title": title.strip(),
            "description": description.strip(),
            "priority": priority,
            "document_ids": selected_docs,
            "batch_ids": [x.strip() for x in batch_text.split(",") if x.strip()],
            "equipment_ids": [x.strip() for x in eq_text.split(",") if x.strip()],
        })
    except Exception as exc:
        api_error(str(exc)[:300])
        return
    st.session_state["last_create_sig"] = signature
    st.session_state["last_create_at"] = now
    inv_id = created.get("investigation_id")
    st.session_state["inv_id"] = inv_id
    st.success(f"Investigasi dibuat oleh server: {inv_id} (status {created.get('status')}).")
    if selected_docs:
        assoc, assoc_error = post_json(
            INV_ROUTER, "documents", {"document_ids": selected_docs},
            investigation_id=inv_id,
        )
        if assoc_error:
            st.warning(f"Investigasi dibuat, tetapi dokumen gagal dikaitkan: {assoc_error}")
        else:
            st.info(f"Dokumen terkait: status {assoc.get('status')}.")


def _pipeline_view(inv_id: str) -> None:
    inv = INV
    outputs = OUTPUTS
    help_popover(
        "Pipeline 9 tahap",
        "Setiap tahap memproses investigasi secara berurutan. Anda dapat menjalankannya "
        "satu per satu atau sekaligus. Status 'Siap dijalankan' berarti tahap itu boleh "
        "dijalankan berikutnya.",
    )
    st.subheader("Pipeline 9 tahap")
    states = {s["n"]: stage_state(s, inv, outputs) for s in STAGES}
    completed = sum(1 for s in STAGES if states[s["n"]] == "COMPLETED")
    st.progress(completed / 9, text=f"{completed}/9 tahap selesai (diukur dari output agent)")

    for stage in STAGES:
        state = states[stage["n"]]
        with st.container(border=True):
            c1, c2, c3 = st.columns([0.6, 4, 2])
            c1.markdown(f"**{stage['n']}**")
            c2.markdown(f"**{stage.get('friendly', stage['label'])}**")
            c3.markdown(badge(STATE_LABEL.get(state, state)), unsafe_allow_html=True)
            st.caption(stage["desc"] + f" (tahap internal: {stage['label']})")
            out = next((o for o in reversed(outputs)
                        if o.get("agent_id") == stage["agent"]), None)
            if out:
                st.caption(
                    f"Output: {out.get('status')} · {out.get('executed_at') and ts(out.get('executed_at'))}"
                    f" · validator {out.get('validator')}"
                )
                with st.expander("Detail teknis tahap ini (untuk admin)"):
                    kv("Validator", out.get("validator"))
                    st.json(out.get("data", {}), expanded=False)
            elif state == "FAILED":
                st.error("Status investigasi sudah melewati tahap ini, tetapi tidak ada output "
                         "agent yang berhasil. Perlu ditinjau ulang.")
            if state == "READY" and ACTIONS_ALLOWED:
                if st.button(f"Jalankan tahap {stage['n']}: {stage['label']}",
                             key=f"run_{stage['frag']}", type="primary"):
                    result, error = post(INV_ROUTER, stage["frag"], investigation_id=inv_id)
                    if error:
                        api_error(error)
                    else:
                        st.success(f"{stage['label']} -> {result.get('status')}")
                        st.rerun()

    ready = [s for s in STAGES if states[s["n"]] == "READY"]
    if ready and ACTIONS_ALLOWED:
        if st.button("Jalankan tahap berikutnya", key="run_next"):
            result, error = post(INV_ROUTER, ready[0]["frag"], investigation_id=inv_id)
            if error:
                api_error(error)
            else:
                st.success(f"{ready[0]['label']} -> {result.get('status')}")
                st.rerun()
        if st.button("Jalankan semua tahap tersisa", key="run_all", type="primary"):
            progress = st.status("Menjalankan tahap...", expanded=True)
            for stage in STAGES:
                state = stage_state(stage, INV, OUTPUTS)
                if state != "READY":
                    continue
                progress.write(f"Menjalankan {stage['n']}. {stage['label']}...")
                result, error = post(INV_ROUTER, stage["frag"], investigation_id=inv_id)
                if error:
                    progress.write(f"GAGAL: {error}")
                    break
                refreshed = load_artifacts(inv_id)
                if refreshed:
                    globals()["INV"] = refreshed.get("investigation", {}) or {}
                    globals()["OUTPUTS"] = agent_outputs(refreshed)
            progress.update(label="Selesai", state="complete")
            st.rerun()


def _investigation_workspace() -> None:
    inv_id = CURRENT_ID
    if not inv_id:
        return
    inv = INV
    st.subheader("Investigasi aktif")
    with st.container(border=True):
        st.markdown(f"### {inv.get('title', '-')}")
        kv("ID", inv.get("investigation_id"))
        kv("Status", inv.get("status"))
        kv("Pemilik", inv.get("owner_actor_id") or "tidak tercatat")
        kv("Prioritas", inv.get("priority"))
        kv("Dibuat", ts(inv.get("created_at")))
        kv("Diperbarui", ts(inv.get("updated_at")))
        if inv.get("reviewed_by"):
            kv("Direview oleh", inv.get("reviewed_by"))

    if inv.get("status") == "created":
        st.warning("Dokumen belum dikaitkan. Kaitkan dokumen agar pipeline dapat dimulai.")
        docs = get_or_none(DOC_ROUTER, "") or []
        labels = {d.get("document_id"): f"{d.get('name')} [{d.get('doc_type')}]" for d in docs}
        selected = st.multiselect("Dokumen untuk dikaitkan", list(labels),
                                  format_func=lambda x: labels.get(x, x), key="assoc_docs")
        if selected and st.button("Kaitkan dokumen", key="assoc_btn"):
            result, error = post_json(INV_ROUTER, "documents",
                                      {"document_ids": selected}, investigation_id=inv_id)
            if error:
                api_error(error)
            else:
                st.success(f"Dokumen dikaitkan - status {result.get('status')}.")
                st.rerun()

    tabs = st.tabs([
        "Pipeline", "Gate & Konflik", "Evidence Sufficiency",
        "Retrieval Results & Provenance", "Document & Evidence Explorer", "SOP Consistency",
        "Riwayat",
    ])
    with tabs[0]:
        _pipeline_view(inv_id)
    with tabs[1]:
        st.subheader("Material Conflicts")
        conflicts = get_or_none(INV_ROUTER, "conflicts", investigation_id=inv_id)
        if conflicts is None:
            st.info("Endpoint konflik tidak tersedia atau akses ditolak.")
        else:
            st.metric("Konflik material belum terselesaikan", conflicts.get("unresolved_count", 0))
            if conflicts.get("findings"):
                st.dataframe([{
                    "Entity": f.get("entity"),
                    "Parameter": f.get("parameter"),
                    "Unit": f.get("canonical_unit"),
                    "Waktu": ts(f.get("event_time")),
                    "Nilai": ", ".join(str(v) for v in f.get("values") or []),
                    "Sumber": ", ".join(f.get("sources") or []),
                    "Unresolved": f.get("material_unresolved"),
                } for f in conflicts["findings"]], width="stretch", hide_index=True)
            else:
                st.success("Tidak ada konflik material terdeteksi.")
            st.caption(conflicts.get("note", ""))
    with tabs[2]:
        st.subheader("Evidence Sufficiency")
        render_gate()
    with tabs[3]:
        st.subheader("Retrieval Results & Provenance")
        retrieval = last_output(ARTIFACTS, "retrieval_evidence")
        ids = ((retrieval or {}).get("data") or {}).get("evidence_ids", [])
        st.metric("Evidence hasil retrieval", len(ids))
        for eid in ids[:30]:
            e = EVID_BY_ID.get(eid)
            if e:
                st.write(f"- `{eid}` <- {e.get('document_id')} {e.get('document_version')}: "
                         f"{str(e.get('exact_quote'))[:90]}")
            else:
                st.write(f"- `{eid}` (detail tidak ditemukan pada daftar evidence)")
    with tabs[4]:
        st.subheader("Document & Evidence Explorer")
        st.metric("Evidence tersimpan", len(EVIDENCE))
        if EVIDENCE:
            st.dataframe([{
                "Evidence ID": e.get("evidence_id"),
                "Dokumen": e.get("document_id"),
                "Versi": e.get("document_version"),
                "Verifikasi": e.get("verification_status"),
                "Support": e.get("support"),
                "Kutipan": str(e.get("exact_quote"))[:100],
            } for e in EVIDENCE], width="stretch", hide_index=True)
        else:
            st.info("Belum ada evidence tersimpan.")
    with tabs[6]:
        st.subheader("Riwayat aktivitas analisis")
        st.caption("Urutan terbaru di atas. Detail teknis tersedia untuk admin.")
        if OUTPUTS:
            st.dataframe([{
                "Waktu": ts(o.get("executed_at")),
                "Agent": o.get("agent_id"),
                "Jenis": o.get("output_type"),
                "Status": o.get("status"),
            } for o in reversed(OUTPUTS)], width="stretch", hide_index=True)
        else:
            st.info("Belum ada aktivitas analisis.")
    with tabs[5]:
        st.subheader("SOP Consistency")
        sop = last_output(ARTIFACTS, "sop_consistency")
        if sop:
            data = sop.get("data") or {}
            md_badge(data.get("status"))
            st.caption("Hasil bersifat advisory, bukan sertifikasi kepatuhan.")
            refs = data.get("sop_references") or []
            if refs:
                st.dataframe([{
                    "SOP": r.get("sop_document_id"), "Versi": r.get("sop_version"),
                    "Bagian": r.get("section"),
                    "Kebutuhan": str(r.get("requirement_text"))[:100],
                    "Evidence": ", ".join(r.get("evidence_ids") or []),
                } for r in refs], width="stretch", hide_index=True)
            if data.get("conflicts"):
                for c in data["conflicts"]:
                    st.warning(c)
            else:
                st.success("Tidak ada potensi konflik pada teks SOP yang ditemukan.")
        else:
            st.info("Belum ada hasil konsistensi SOP.")


def page_investigation() -> None:
    st.header("Investigasi")
    if not require_api():
        return
    documents = get_or_none(DOC_ROUTER, "") or []
    investigations = get_or_none(INV_ROUTER, INV_ROUTER.prefix) or []
    if investigations:
        ids = [i.get("investigation_id") for i in investigations]
        current = st.session_state.get("inv_id")
        selected = st.selectbox(
            "Investigasi aktif", ids, index=ids.index(current) if current in ids else None,
            placeholder="Pilih investigasi...",
        )
        if selected and selected != current:
            st.session_state["inv_id"] = selected
            st.rerun()
    if CURRENT_ID:
        _investigation_workspace()
        st.divider()
    _create_investigation(documents)


# ===========================================================================
# Page: Dokumen
# ===========================================================================

def page_documents() -> None:
    st.header("Dokumen")
    if not require_api():
        return
    documents = get_or_none(DOC_ROUTER, "") or []

    st.subheader("Upload dokumen")
    uploaded = st.file_uploader("Pilih file", type=[t.lstrip(".") for t in ALLOWED_UPLOAD_TYPES])
    if uploaded is not None:
        raw = uploaded.getvalue()
        ext = os.path.splitext(uploaded.name)[1].lower()
        size_mb = len(raw) / (1024 * 1024)
        st.markdown(
            f"**File dipilih:** `{uploaded.name}` · {size_mb:.2f} MB · `{ext or 'tanpa ekstensi'}`"
        )
        st.caption("Alur: File Selected -> Validation -> Upload -> Ingestion -> "
                   "Normalization -> Classification -> Chunking -> Indexed")
        valid = True
        if ext not in ALLOWED_UPLOAD_TYPES:
            st.error(f"Ekstensi {ext} tidak diizinkan. Didukung: {', '.join(ALLOWED_UPLOAD_TYPES)}")
            valid = False
        if size_mb > MAX_UPLOAD_MB:
            st.error(f"Ukuran melebihi batas {MAX_UPLOAD_MB} MB.")
            valid = False
        if len(raw) == 0:
            st.error("File kosong.")
            valid = False
        md_badge("VALIDATION PASS" if valid else "VALIDATION FAILED")
        if valid and ACTIONS_ALLOWED and st.button("Upload & proses", type="primary"):
            try:
                result = client.upload(
                    _find(DOC_ROUTER, "POST", "").path, uploaded.name, raw,
                    uploaded.type or "application/octet-stream",
                )
            except Exception as exc:
                api_error(str(exc)[:300])
            else:
                st.success(
                    f"Ingestion selesai: {result.get('document_id')} "
                    f"[{result.get('doc_type')}] status {result.get('status')}."
                )
                with st.container(border=True):
                    kv("Document ID", result.get("document_id"))
                    kv("Tipe terklasifikasi", result.get("doc_type"))
                    kv("Status", result.get("status"))
                    kv("Versi", ", ".join(v.get("version") for v in result.get("versions") or [])
                       or "tidak tersedia")
                st.caption(
                    "Status 'draft' berarti dokumen berhasil diproses dan di-chunk oleh backend; "
                    "jumlah chunk/index tidak diekspos oleh API."
                )
                st.info("Setujui versi SOP di bawah agar menjadi authoritative (hanya lewat manusia).")

    st.subheader("Perpustakaan dokumen")
    if documents:
        f1, f2, f3 = st.columns(3)
        search = f1.text_input("Cari nama/ID", key="doc_search")
        type_filter = f2.multiselect(
            "Tipe", sorted({str(d.get("doc_type")) for d in documents}), key="doc_type_filter")
        status_filter = f3.multiselect(
            "Status", sorted({str(d.get("status")) for d in documents}), key="doc_status_filter")
        filtered = [
            d for d in documents
            if (not search or search.lower() in f"{d.get('name')} {d.get('document_id')}".lower())
            and (not type_filter or str(d.get("doc_type")) in type_filter)
            and (not status_filter or str(d.get("status")) in status_filter)
        ]
        st.caption(f"{len(filtered)} dari {len(documents)} dokumen.")
        st.dataframe([{
            "Document ID": d.get("document_id"),
            "Nama": d.get("name"),
            "Tipe": d.get("doc_type"),
            "Status": d.get("status"),
            "Owner role": d.get("owner_role"),
            "Jumlah versi": d.get("version_count"),
        } for d in filtered], width="stretch", hide_index=True)

        detail_id = st.selectbox(
            "Lihat detail dokumen", [d.get("document_id") for d in filtered],
            index=None, placeholder="Pilih document ID...", key="doc_detail",
        )
        if detail_id:
            detail = None
            try:
                _dr = _find(DOC_ROUTER, "GET", "{document_id}")
                if _dr:
                    detail = client.get(_with(_dr.path, document_id=detail_id))
            except Exception as exc:
                api_error(str(exc)[:300])
            if detail:
                with st.container(border=True):
                    kv("Document ID", detail.get("document_id"))
                    kv("Nama", detail.get("name"))
                    kv("Judul", detail.get("title"))
                    kv("Tipe", detail.get("doc_type"))
                    kv("Status", detail.get("status"))
                    kv("Owner role", detail.get("owner_role"))
                    kv("Versi disetujui", (detail.get("approved_version") or {}).get("version")
                       if isinstance(detail.get("approved_version"), dict)
                       else detail.get("approved_version"))
                    for v in detail.get("versions") or []:
                        st.write(f"- {v.get('version')} [{v.get('status')}] hash "
                                 f"{str(v.get('sha256'))[:12]}... disetujui oleh "
                                 f"{v.get('approved_by') or '-'}")
                st.caption("Unduh dokumen asli belum tersedia melalui API pada versi ini.")
    else:
        st.info("Belum ada dokumen.")

    st.subheader("Setujui versi SOP (human-only)")
    st.caption("Upload = DRAFT. Hanya approval manusia yang menjadikan SOP authoritative.")
    doc_ids = [d.get("document_id") for d in documents]
    if doc_ids:
        doc_id = st.selectbox("Document ID", doc_ids)
    else:
        doc_id = st.text_input("Document ID")
    if doc_id and ACTIONS_ALLOWED and st.button("Setujui versi terbaru"):
        result, error = post(DOC_ROUTER, "approve", document_id=doc_id)
        if error:
            api_error(error)
        else:
            st.success(f"Versi {result.get('document_id')} disetujui - status {result.get('status')}.")


# ===========================================================================
# Page: Bukti
# ===========================================================================

def page_evidence() -> None:
    st.header("Bukti (Evidence)")
    inv_id = require_investigation()
    if not inv_id:
        return
    evidence = EVIDENCE
    query = st.text_input("Cari Evidence ID")
    status_filter = st.multiselect(
        "Filter status verifikasi",
        sorted({str(e.get("verification_status")) for e in evidence}),
    )
    doc_filter = st.multiselect(
        "Filter dokumen", sorted({str(e.get("document_id")) for e in evidence})
    )
    rows = [
        e for e in evidence
        if (not query or query.lower() in str(e.get("evidence_id", "")).lower())
        and (not status_filter or str(e.get("verification_status")) in status_filter)
        and (not doc_filter or str(e.get("document_id")) in doc_filter)
    ]
    st.caption(f"{len(rows)} dari {len(evidence)} evidence ditampilkan.")
    if not rows:
        st.info("Tidak ada evidence yang cocok dengan filter.")
    for e in rows[:100]:
        with st.expander(f"{e.get('evidence_id')} · {e.get('document_id')} {e.get('document_version')}"):
            col1, col2 = st.columns(2)
            with col1:
                kv("Evidence ID", e.get("evidence_id"))
                kv("Investigasi (owner)", e.get("investigation_id"))
                kv("Dokumen sumber", e.get("document_id"))
                kv("Versi dokumen", e.get("document_version"))
                kv("Halaman", e.get("page_number"))
                with st.expander("Detail teknis evidence"):
                    kv("Bagian", e.get("section"))
                    kv("Source hash (SHA-256)", e.get("source_hash"))
                    kv("Source chunk", "tidak tersedia pada model Evidence")
            with col2:
                kv("Status verifikasi", e.get("verification_status"))
                kv("Metode ekstraksi", e.get("extraction_method"))
                kv("Confidence", e.get("confidence"))
                kv("Support", e.get("support"))
                kv("Timestamp", ts(e.get("timestamp")))
                kv("Dikutip hipotesis", ", ".join(e.get("cited_by") or []) or "belum")
            st.markdown("**Exact source quote**")
            st.code(str(e.get("exact_quote") or ""), language=None)
            st.caption(
                "VERIFIED hanya dinyatakan bila verifier backend benar-benar melaporkannya; "
                "status di atas adalah nilai aktual dari API."
            )


# ===========================================================================
# Page: Timeline
# ===========================================================================

def page_timeline() -> None:
    st.header("Timeline")
    inv_id = require_investigation()
    if not inv_id:
        return
    events = ARTIFACTS.get("timeline_events", []) or []
    conflicting = [e for e in events if e.get("is_conflicting")]
    metrics = st.columns(3)
    metrics[0].metric("Event", len(events))
    metrics[1].metric("Event berkonflik", len(conflicting))
    metrics[2].metric("Tanpa waktu", sum(1 for e in events if not e.get("event_time")))
    if not events:
        st.info("Belum ada event timeline. Jalankan Timeline Reconstruction.")
        return
    st.dataframe([{
        "Waktu": ts(e.get("event_time")),
        "Tipe": e.get("event_type"),
        "Entity": e.get("entity") or "tidak tersedia",
        "Parameter": e.get("parameter") or "tidak tersedia",
        "Nilai": e.get("value") if e.get("value") is not None else "tidak tersedia",
        "Unit": e.get("unit") or "tidak tersedia",
        "Konflik": "YA" if e.get("is_conflicting") else "tidak",
        "Deskripsi": str(e.get("description"))[:100],
    } for e in sorted(events, key=lambda x: (x.get("event_time") is None, x.get("event_time") or 0))],
        width="stretch", hide_index=True)
    st.caption(
        "Measurement hanya ditampilkan bila tertulis eksplisit di sumber; "
        "field yang tidak ada ditampilkan 'tidak tersedia', bukan dikarang."
    )
    with st.expander("Detail event (pilih ID)"):
        event_id = st.selectbox("Event ID", [e.get("event_id") for e in events])
        ev = next((e for e in events if e.get("event_id") == event_id), None)
        if ev:
            st.json(ev)


# ===========================================================================
# Page: RCA
# ===========================================================================

def page_rca() -> None:
    st.header("Root Cause Analysis")
    inv_id = require_investigation()
    if not inv_id:
        return
    render_gate()
    hypotheses = ARTIFACTS.get("hypotheses", []) or []
    if not hypotheses:
        st.info("Tidak ada hipotesis. Ini benar bila gate menyatakan bukti kurang/tidak ada deviasi.")
        return
    st.caption("Semua hipotesis adalah KANDIDAT - bukan bukti, bukan keputusan.")
    for h in hypotheses:
        with st.container(border=True):
            c1, c2, c3 = st.columns([0.7, 4, 2.5])
            c1.markdown(f"**H{h.get('rank')}**")
            c2.markdown(f"**{h.get('description')}**")
            c3.markdown(badge(h.get("status")) + badge(h.get("confidence_assessment")),
                        unsafe_allow_html=True)
            kv("Hypothesis ID", h.get("hypothesis_id"))
            kv("Metode", h.get("method"))
            kv("Supporting evidence", ", ".join(h.get("supporting_evidence_ids") or []) or "tidak ada")
            kv("Contradicting evidence",
               ", ".join(h.get("contradicting_evidence_ids") or []) or "tidak ada")
            kv("Historical incident IDs", ", ".join(h.get("historical_incident_ids") or []) or "tidak ada")
            if h.get("assumptions"):
                st.write("**Asumsi:**")
                for a in h["assumptions"]:
                    st.write(f"- {a}")
            if h.get("missing_information"):
                st.write("**Informasi yang kurang:**")
                for m in h["missing_information"]:
                    st.write(f"- {m}")
            if h.get("reasoning_summary"):
                st.caption(h["reasoning_summary"])
            if h.get("historical_incident_ids") and not h.get("supporting_evidence_ids"):
                st.info("Hipotesis berbasis historis: kemiripan bukan bukti kausalitas.")
            for eid in (h.get("supporting_evidence_ids") or [])[:5]:
                ev = EVID_BY_ID.get(eid)
                if ev:
                    st.caption(f"{eid}: {str(ev.get('exact_quote'))[:140]}")
                else:
                    st.caption(f"{eid}: detail evidence tidak dapat di-resolve.")


# ===========================================================================
# Page: CAPA
# ===========================================================================

def page_capa() -> None:
    st.header("CAPA")
    inv_id = require_investigation()
    if not inv_id:
        return
    capas = ARTIFACTS.get("capa_recommendations", []) or []
    capa_out = last_output(ARTIFACTS, "capa_proposals")
    note = ((capa_out or {}).get("data") or {}).get("note")
    if note:
        st.caption(note)
    if not capas:
        st.info("Tidak ada rekomendasi CAPA. Ini benar bila gate tidak mengizinkan analisis kausal.")
        return
    st.caption("Semua rekomendasi berstatus PROPOSED - belum disetujui manusia.")
    groups = {"containment": "Containment", "corrective": "Corrective", "preventive": "Preventive"}
    tabs = st.tabs(list(groups.values()))
    for tab, (key, label) in zip(tabs, groups.items()):
        with tab:
            items = [c for c in capas if c.get("action_type") == key]
            if not items:
                st.write("Tidak ada.")
            for c in items:
                with st.container(border=True):
                    st.markdown(f"**{c.get('capa_id')}** " + badge(c.get("approval_status")),
                                unsafe_allow_html=True)
                    st.write(c.get("description"))
                    kv("Hipotesis terkait", c.get("hypothesis_id"))
                    kv("Expected outcome", c.get("expected_outcome"))
                    kv("Risk considerations", c.get("risk_considerations"))
                    kv("Effectiveness check", c.get("effectiveness_check"))
                    kv("Verification method", c.get("verification_method"))
                    kv("Responsible role", c.get("responsible_role"))
                    kv("Supporting evidence", ", ".join(c.get("supporting_evidence_ids") or []) or "tidak ada")
                    if c.get("sop_references"):
                        with st.expander("Referensi SOP"):
                            st.json(c["sop_references"])


# ===========================================================================
# Page: Laporan
# ===========================================================================

def page_reports() -> None:
    st.header("Laporan")
    inv_id = require_investigation()
    if not inv_id:
        return
    reports = ARTIFACTS.get("reports", []) or []
    if not reports:
        st.info("Belum ada laporan. Jalankan Report Generation.")
        return
    for report in reports:
        st.markdown(
            f"<div class='pg-banner warn'>DRAFT - REQUIRES HUMAN REVIEW · status: "
            f"{html.escape(str(report.get('status')))} · {html.escape(str(report.get('report_id')))}</div>",
            unsafe_allow_html=True,
        )
        st.markdown(report.get("content") or "(laporan kosong)")
        if report.get("approved_by"):
            st.caption(f"Disetujui: {report.get('approved_by')}")


# ===========================================================================
# Page: Quality Review
# ===========================================================================

def page_review() -> None:
    st.header("Human Review & Approval")
    help_popover(
        "Review & approval",
        "Ajukan investigasi untuk review terlebih dahulu. Setujui/Tolak hanya aktif saat "
        "status human_review, dan Tutup hanya setelah approved. Hanya role qa_approver "
        "yang dapat memutuskan; AI/system ditolak.",
    )
    if not require_api():
        return
    st.caption(
        f"Role saat ini: {ROLE_LABELS.get(st.session_state['actor_role'])}. "
        "Persetujuan hanya untuk manusia berwenang (qa_approver); AI/system ditolak 403."
    )
    investigations = get_or_none(INV_ROUTER, INV_ROUTER.prefix) or []
    pending = get_or_none(INV_ROUTER, "pending-reviews") or []

    st.subheader("Antrian review")
    if pending:
        st.dataframe([{
            "ID": i.get("investigation_id"), "Judul": i.get("title"),
            "Status": i.get("status"), "Pemilik": i.get("owner_actor_id"),
            "Diminta": ts(i.get("review_requested_at")),
        } for i in pending], width="stretch", hide_index=True)
    else:
        st.info("Tidak ada investigasi yang menunggu review manusia.")

    ids = [i.get("investigation_id") for i in investigations]
    if not ids:
        st.info("Belum ada investigasi.")
        return
    selected = st.selectbox("Investigasi untuk direview", ids, index=None,
                            placeholder="Pilih investigasi...")
    if not selected:
        return

    artifacts = load_artifacts(selected)
    if not artifacts:
        return
    inv = artifacts.get("investigation", {}) or {}
    hyps = artifacts.get("hypotheses", []) or []
    capas = artifacts.get("capa_recommendations", []) or []
    reports = artifacts.get("reports", []) or []
    gate = None
    for out in reversed(inv.get("agent_outputs") or []):
        if out.get("output_type") == "root_cause_hypotheses":
            gate = (out.get("data") or {}).get("evidence_sufficiency")
            break

    with st.container(border=True):
        st.markdown(f"### {inv.get('title')}")
        kv("ID", inv.get("investigation_id"))
        kv("Status workflow", inv.get("status"))
        kv("Gate bukti", gate or "belum ada")
        kv("Hipotesis", len(hyps))
        kv("CAPA (proposed)", sum(1 for c in capas if c.get("approval_status") == "proposed"))
        kv("Laporan", ", ".join(f"{r.get('report_id')}:{r.get('status')}" for r in reports) or "belum ada")
        kv("Pemilik", inv.get("owner_actor_id") or "tidak tercatat")

    conflicts = get_or_none(INV_ROUTER, "conflicts", investigation_id=selected)
    if conflicts:
        st.metric("Konflik material belum terselesaikan", conflicts.get("unresolved_count", 0))

    st.subheader("Riwayat review")
    reviews = get_or_none(INV_ROUTER, "reviews", investigation_id=selected) or []
    if reviews:
        st.dataframe([{
            "Actor": r.get("actor_id"), "Role": r.get("role"), "Aksi": r.get("action"),
            "Waktu": ts(r.get("timestamp")),
        } for r in reviews], width="stretch", hide_index=True)
    else:
        st.caption("Belum ada catatan review tersimpan (HumanReview belum dibuat oleh endpoint).")

    st.subheader("Tindakan keputusan")
    st.caption("Semua tombol memanggil API; UI tidak pernah mengubah keputusan sendiri.")
    if inv.get("status") == "report_generation":
        if st.button("Ajukan untuk review manusia (submit-review)", type="primary", key="submit_review"):
            result, error = post(INV_ROUTER, "submit-review", investigation_id=selected)
            if error:
                api_error(error)
            else:
                st.success(f"Diajukan -> status {result.get('status')}")
                st.rerun()
        st.info("Status masih report_generation: ajukan review sebelum keputusan manusia.")
    confirm = st.checkbox("Saya sudah meninjau bukti, konflik, CAPA, dan laporan sebelum memutuskan.")
    _status = inv.get("status")
    _can_decide = _status == "human_review"
    _can_close = _status == "approved"
    if not _can_decide:
        st.caption(
            f"Status saat ini '{_status}'. Tombol Setujui/Tolak hanya aktif pada status "
            "'human_review' (ajukan review terlebih dahulu)."
        )
    if not _can_close:
        st.caption("Tombol Tutup hanya aktif setelah investigasi berstatus 'approved'.")
    c1, c2, c3 = st.columns(3)
    for col, frag, label, enabled in (
        (c1, "approve", "Setujui (approve)", _can_decide),
        (c2, "reject", "Tolak (reject)", _can_decide),
        (c3, "close", "Tutup (close)", _can_close),
    ):
        if col.button(label, key=f"dec_{frag}", disabled=not confirm or not enabled):
            result, error = post(INV_ROUTER, frag, investigation_id=selected)
            if error:
                api_error(error)
            else:
                st.success(f"{label} -> status {result.get('status')}")
                st.rerun()


# ===========================================================================
# Page: Audit
# ===========================================================================

def page_audit() -> None:
    st.header("Audit Trail")
    inv_id = require_investigation()
    if not inv_id:
        return
    audit = get_or_none(INV_ROUTER, "audit", investigation_id=inv_id)
    if audit is None:
        st.warning(
            f"Audit tidak dapat dibaca dengan role "
            f"{ROLE_LABELS.get(st.session_state['actor_role'])}. Endpoint memerlukan izin "
            "view_audit_log (qa_reviewer, qa_approver, qa_auditor, it_admin)."
        )
        return
    c1, c2 = st.columns(2)
    c1.metric("Audit event (investigasi)", audit.get("count", 0))
    c2.metric("Hash chain", "VALID" if audit.get("chain_verified") else "TIDAK VALID")
    st.caption(f"Panjang rantai global: {audit.get('chain_length')} event.")
    if not audit.get("chain_verified"):
        st.error("Masalah rantai: " + "; ".join(audit.get("chain_issues", [])))
    events = audit.get("events", [])
    if events:
        st.dataframe([{
            "Waktu": ts(e.get("timestamp")),
            "Actor": e.get("actor_id"),
            "Role": e.get("actor_role") or e.get("actor_type"),
            "Aksi": e.get("action"),
            "Target": f"{e.get('entity_type')}:{e.get('entity_id')}",
            "Prev": str(e.get("previous_hash"))[:10],
            "Hash": str(e.get("event_hash"))[:10],
        } for e in events], width="stretch", hide_index=True)
        with st.expander("Detail teknis event audit"):
            event_id = st.selectbox("Event ID", [e.get("event_id") for e in events])
            st.json(next((e for e in events if e.get("event_id") == event_id), {}))
    st.caption(audit.get("note", ""))


# ===========================================================================
# Page: Retrieval & Evaluasi
# ===========================================================================

def page_retrieval() -> None:
    st.header("Retrieval & Evaluasi")
    inv_id = require_investigation()
    if not inv_id:
        return
    st.subheader("Retrieval Results & Provenance")
    retrieval = last_output(ARTIFACTS, "retrieval_evidence")
    ids = ((retrieval or {}).get("data") or {}).get("evidence_ids", [])
    st.metric("Evidence hasil retrieval", len(ids))
    for eid in ids[:30]:
        e = EVID_BY_ID.get(eid)
        st.write(f"- `{eid}` <- {e.get('document_id') if e else '?'} "
                 f"{(e or {}).get('document_version') or ''}: "
                 f"{str((e or {}).get('exact_quote'))[:90]}")

    st.subheader("Material Conflicts")
    conflicts = get_or_none(INV_ROUTER, "conflicts", investigation_id=inv_id)
    if conflicts:
        st.metric("Belum terselesaikan", conflicts.get("unresolved_count", 0))
        if conflicts.get("findings"):
            st.dataframe(conflicts["findings"], width="stretch", hide_index=True)
        else:
            st.success("Tidak ada konflik material.")
        st.caption(conflicts.get("note", ""))
    else:
        st.info("Data konflik tidak tersedia.")

    st.subheader("Coverage Assessment")
    gate = gate_summary() or {}
    if gate.get("missing_information"):
        for m in gate["missing_information"]:
            st.write(f"- {m}")
    else:
        st.caption("Tidak ada catatan coverage dari gate.")

    st.subheader("Controlled Retrieval Benchmark v1")
    st.caption(
        "Benchmark dibekukan di pharmaguard_synthetic_e2e/controlled_benchmark_v1. "
        "Dijalankan dari CLI (bukan dari UI) agar ground truth tidak berubah."
    )
    st.code(
        "python pharmaguard_synthetic_e2e/controlled_benchmark_v1/verify_hashes.py\n"
        "python pharmaguard_synthetic_e2e/controlled_benchmark_v1/run_benchmark.py "
        "--level medium --data-dir <tmp> --out out.json",
        language="powershell",
    )
    st.caption(
        "Embedding: bila Ollama tidak tersedia, backend memakai hash deterministik "
        "(NON-SEMANTIK) dan tidak diberi bobot semantik pada RRF."
    )


# ===========================================================================
# Page: LLM Shadow
# ===========================================================================

def page_llm_shadow() -> None:
    st.header("LLM Shadow Inspection (experimental)")
    inv_id = require_investigation()
    if not inv_id:
        return
    st.markdown(
        "<div class='pg-banner warn'>EXPERIMENTAL Shadow Mode - BUKAN hasil investigasi resmi. "
        "Tidak pernah mengubah status, RCA, CAPA, approval, atau audit.</div>",
        unsafe_allow_html=True,
    )
    shadows = get_or_none(INV_ROUTER, "llm-shadows", investigation_id=inv_id)
    if shadows is None:
        st.info("Data shadow tidak tersedia atau akses ditolak.")
        return
    st.metric("Shadow output", shadows.get("count", 0))
    if not shadows.get("items"):
        st.info("Belum ada output shadow untuk investigasi ini. Aktifkan "
                "PHARMAGUARD_LLM_AGENT_MODE=shadow dengan provider Hermes.")
    for item in shadows.get("items", []):
        title = (f"{item.get('agent_name')} · {item.get('model')} · "
                 f"grounded={item.get('fully_grounded')}")
        with st.expander(title):
            kv("Shadow ID", item.get("shadow_id"))
            kv("Agent", item.get("agent_name"))
            kv("Tipe output", item.get("output_type"))
            kv("Model", item.get("model"))
            kv("Dipanggil", item.get("called"))
            kv("JSON valid", item.get("valid_json"))
            kv("Pydantic valid", item.get("pydantic_valid"))
            kv("Fully grounded", item.get("fully_grounded"))
            kv("Latency", f"{item.get('latency')}s")
            kv("Dibuat", ts(item.get("created_at")))
            payload = item.get("payload") or {}
            if payload.get("error"):
                st.error(f"Kegagalan provider/validasi: {payload['error']}")
            grounding = payload.get("grounding") or {}
            if grounding:
                kv("Invented evidence IDs", ", ".join(grounding.get("invented_evidence_ids") or []) or "tidak ada")
                kv("Supported claims", len(grounding.get("supported") or []))
                kv("Unsupported claims", len(grounding.get("unsupported") or []))
            with st.expander("Detail teknis shadow (eksperimental, bukan hasil resmi)"):
                st.json(payload)


# ===========================================================================
# Page: Pengaturan
# ===========================================================================

def page_settings() -> None:
    st.header("Pengaturan & Status")
    st.subheader("API connection status")
    md_badge("READY" if API["ok"] else "DISCONNECTED")
    kv("API URL", API_URL)
    if not API["ok"]:
        st.error(f"API tidak terhubung: {API['error']}")
        st.caption("Jalankan: .venv\\Scripts\\python.exe -m uvicorn pharmaguard.main:app --port 8000")
        return
    st.subheader("Environment")
    kv("Aplikasi", META.get("app"))
    kv("Versi", META.get("version"))
    kv("Environment", META.get("environment"))
    kv("LLM provider (konfigurasi)", META.get("llm_provider"))
    kv("LLM model (konfigurasi)", META.get("llm_model"))
    kv("Database path", DATA_DIR)
    kv("Koneksi production", "YA" if IS_PRODUCTION else "TIDAK")
    kv("Klasifikasi data", "SYNTHETIC / FICTIONAL" if not IS_PRODUCTION else "PRODUCTION - TIDAK BOLEH DIPAKAI DEMO")
    if IS_PRODUCTION:
        st.error("Production database terdeteksi sebagai target. Operasi tulis diblokir pada mode demo.")
    else:
        st.success("Temporary database - production tidak tersentuh.")

    st.subheader("Identitas & otorisasi")
    kv("Actor ID", st.session_state["actor_id"])
    kv("Role", ROLE_LABELS.get(st.session_state["actor_role"]))
    st.caption(
        "Mode auth default prototipe adalah 'legacy' (header X-Actor-*). Pada mode 'token', "
        "header diabaikan dan role diambil dari klaim token yang divalidasi server. "
        "Backend tetap menjadi otoritas; UI tidak memberi wewenang."
    )
    st.caption("AI/system tidak dapat menyetujui (403). Persetujuan hanya milik manusia berwenang.")

    st.subheader("Dokumentasi")
    st.write("- API docs: " + API_URL + "/docs")
    st.write("- User guide: docs/user_guide.md")
    st.write("- Menjalankan demo: docs/running_the_demo.md")
    st.write("- Kontribusi batas penggunaan: pharmaguard_prototype_freeze/INTENDED_USE_AND_LIMITATIONS.md")


# ===========================================================================
# Page: Demo Center
# ===========================================================================

DEMO_SCENARIOS = [
    {
        "id": "DEMO-01",
        "title": "Bukti cukup dengan penyimpangan",
        "description": "SOP penyimpanan + laporan deviasi dengan pengukuran eksplisit di atas batas.",
        "expected": "SUFFICIENT_EVIDENCE",
        "docs": [
            ("SOP-ENV-001.pdf",
             "SOP-ENV-001: storage temperature must remain within 20-25 C. "
             "Verify monitoring records before batch release."),
            ("DEVIATION-D-001.pdf",
             "Deviation report D-001. Sensor T-101 reported 28.4 C at 2026-11-02 10:05:00 "
             "during Campaign C42 at EQ-01; batch B-42. Limit is 25.0 C. "
             "Monitoring complete: full 24h period, all records reviewed."),
        ],
    },
    {
        "id": "DEMO-02",
        "title": "Bukti tidak cukup",
        "description": "Catatan deviasi tanpa pengukuran; catatan kalibrasi tidak tersedia.",
        "expected": "INSUFFICIENT_EVIDENCE",
        "docs": [
            ("DEV-NOTE-002.pdf",
             "Deviation note: batch B-999 had an unusual temperature reading. "
             "Calibration record unavailable. No measured value recorded."),
        ],
    },
    {
        "id": "DEMO-03",
        "title": "Operasi normal",
        "description": "Seluruh pembacaan dalam rentang spesifikasi dan monitoring lengkap.",
        "expected": "NO_DEVIATION_DETECTED",
        "docs": [
            ("LOG-ROOM-001.pdf",
             "Temperature monitoring log for WH-01. Sensor T-301 reported 22.0 C at "
             "2026-11-02 09:00:00. Acceptable range 20-25 C. "
             "Monitoring complete: full 24h period, all records reviewed."),
            ("SOP-ENV-002.pdf",
             "SOP-ENV-002: storage temperature must remain within 20-25 C. "
             "Routine verification of monitoring records is required."),
        ],
    },
    {
        "id": "DEMO-04",
        "title": "Bukti bertentangan",
        "description": "Dua sumber melaporkan nilai berbeda untuk sensor dan timestamp yang sama.",
        "expected": "INSUFFICIENT_EVIDENCE",
        "docs": [
            ("SENSOR-A.pdf",
             "Sensor T-101 reported 26.1 C at 2026-11-02 10:05:00."),
            ("SENSOR-B.pdf",
             "Sensor T-101 reported 29.3 C at 2026-11-02 10:05:00. "
             "Temperature readings disagree for the same timestamp."),
        ],
    },
]


def _demo_pdf(text: str) -> bytes:
    import io

    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_textbox(fitz.Rect(56, 56, 540, 780), text, fontsize=10)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


def _run_demo_scenario(scenario: Dict[str, Any], auto_run: bool) -> None:
    if not ACTIONS_ALLOWED:
        st.error("Operasi tulis diblokir (API mati atau database production terdeteksi).")
        return
    try:
        doc_ids = []
        for name, text in scenario["docs"]:
            result = client.upload(
                _find(DOC_ROUTER, "POST", "").path, name, _demo_pdf(text),
                "application/pdf",
            )
            doc_ids.append(result["document_id"])
        created = client.post(_find(INV_ROUTER, "POST", "").path, {
            "title": f"{scenario['id']} - {scenario['title']}",
            "description": scenario["description"],
            "priority": 3,
            "document_ids": doc_ids,
        })
        inv_id = created["investigation_id"]
        client.post(
            _with(_find(INV_ROUTER, "POST", "documents").path, investigation_id=inv_id),
            {"document_ids": doc_ids},
        )
        st.session_state["inv_id"] = inv_id
        st.success(f"Investigasi dibuat: {inv_id} ({len(doc_ids)} dokumen).")
        if auto_run:
            progress = st.status("Menjalankan 9 tahap...", expanded=True)
            gate = None
            for stage in STAGES:
                progress.write(f"{stage['n']}. {stage['label']}")
                client.post(_with(_find(INV_ROUTER, "POST", stage["frag"]).path,
                                  investigation_id=inv_id))
                arts = client.get(_with(_find(INV_ROUTER, "GET", "artifacts").path,
                                        investigation_id=inv_id))
                rca = next((o for o in (arts.get("investigation", {}) or {}).get("agent_outputs", [])
                            if o.get("output_type") == "root_cause_hypotheses"), None)
                gate = ((rca or {}).get("data") or {}).get("evidence_sufficiency") or gate
            progress.update(label="9 tahap selesai", state="complete")
            st.metric("Evidence sufficiency", gate or "tidak tersedia")
            if gate == scenario["expected"]:
                st.success(f"Sesuai ekspektasi scenario ({scenario['expected']}).")
            else:
                st.warning(
                    f"Hasil aktual '{gate}' berbeda dari ekspektasi scenario "
                    f"'{scenario['expected']}'. Dicatat sebagai temuan, tidak diubah."
                )
        st.info("Buka halaman Investigasi / bukti / RCA untuk meninjau artefaknya.")
    except Exception as exc:
        st.error(f"Scenario gagal: {str(exc)[:300]}")


def page_demo_center() -> None:
    st.header("Demo Center")
    st.caption(
        "Preset sintetis untuk mendemonstrasikan alur investigasi. Semua dokumen dibuat "
        "secara in-memory dan diunggah lewat API; database production tidak dipakai."
    )
    if not require_api():
        return
    auto_run = st.toggle("Jalankan seluruh 9 tahap setelah investigasi dibuat", value=True)
    for scenario in DEMO_SCENARIOS:
        with st.container(border=True):
            c1, c2 = st.columns([5, 2])
            with c1:
                st.markdown(f"**{scenario['id']} - {scenario['title']}**")
                st.write(scenario["description"])
                st.caption("Dokumen: " + ", ".join(d[0] for d in scenario["docs"]))
            with c2:
                md_badge("EXPECTED " + scenario["expected"])
                if st.button(f"Jalankan {scenario['id']}", key=f"demo_{scenario['id']}",
                             type="primary"):
                    _run_demo_scenario(scenario, auto_run)
    st.divider()
    st.caption(
        "Reset data demo hanya lewat script dengan konfirmasi eksplisit: "
        "scripts\\reset_pharmaguard_demo.ps1 -Confirm. Script menolak path database production."
    )


# ===========================================================================
# Page: Help Center
# ===========================================================================

HELP_TOPICS = [
    ("Apa itu Investigasi?",
     "Wadah untuk satu penyimpangan yang sedang diselidiki. Berisi dokumen, bukti, "
     "kronologi, hipotesis, usulan tindakan, dan laporan."),
    ("Apa itu Evidence (bukti)?",
     "Potongan teks dari dokumen sumber yang relevan, dengan nomor EV-*, hash, dan "
     "status verifikasi. Bukti bisa ditelusur kembali ke dokumen asalnya."),
    ("Apa arti 'Bukti Belum Mencukupi'?",
     "Dokumen yang tersedia belum memberikan informasi cukup untuk menyimpulkan akar "
     "penyebab secara bertanggung jawab. Sistem sengaja tidak menebak. Tambahkan "
     "dokumen pengukuran, catatan mesin, atau informasi terkait lalu jalankan ulang."),
    ("Apa arti 'Tidak Ditemukan Penyimpangan'?",
     "Berdasarkan bukti dan cakupan monitoring yang diperiksa, tidak ada indikator "
     "penyimpangan. Ini bukan jaminan tidak ada masalah di luar cakupan data."),
    ("Apa perbedaan RCA dan CAPA?",
     "RCA (analisis akar penyebab) menghasilkan kemungkinan penyebab. CAPA adalah "
     "usulan tindakan untuk menangani dan mencegahnya. Keduanya masih usulan sampai "
     "disetujui manusia."),
    ("Mengapa sistem tidak menyimpulkan akar penyebab?",
     "Karena bukti belum mencukupi, bertentangan, atau cakupan monitoring belum jelas. "
     "Kesimpulan paksa akan berbahaya untuk keputusan GMP."),
    ("Siapa yang boleh menyetujui?",
     "Hanya manusia dengan role qa_approver. AI/system selalu ditolak. Approval "
     "dilakukan setelah investigasi diajukan untuk review."),
    ("Mengapa laporan masih DRAFT?",
     "Pelaporan hanya final setelah ditinjau dan disetujui manusia melalui workflow resmi."),
    ("Apa itu LLM Shadow?",
     "Uji coba model bahasa yang berjalan di latar belakang. Hasilnya eksperimental, "
     "disimpan terpisah, dan tidak pernah mengubah keputusan resmi."),
    ("Kenapa ada MODE DEMO dan PILOT?",
     "Demo memakai database demo terisolasi untuk latihan. Pilot memakai database persisten "
     "terpisah untuk penggunaan terkendali. Keduanya bukan sistem GMP production."),
]


def page_help() -> None:
    st.header("Help Center")
    st.caption(
        "Penjelasan singkat istilah dan alur. Untuk panduan lengkap lihat "
        "docs/USER_GUIDE.md dan docs/PRODUCT_MANUAL.md."
    )
    query = st.text_input("Cari topik bantuan")
    for title, body in HELP_TOPICS:
        if query and query.lower() not in (title + " " + body).lower():
            continue
        with st.expander(title):
            st.write(body)
    st.divider()
    st.subheader("Alur kerja singkat")
    st.markdown(
        "1. Upload dokumen -> 2. Buat investigasi -> 3. Jalankan analisis -> "
        "4. Periksa bukti & kronologi -> 5. Tinjau hipotesis & CAPA -> "
        "6. Hasilkan draf laporan -> 7. Ajukan review manusia -> 8. Approve/Reject -> 9. Tutup"
    )


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

PAGES = {
    "Ringkasan": page_overview,
    "Investigasi": page_investigation,
    "Dokumen": page_documents,
    "Bukti": page_evidence,
    "Timeline": page_timeline,
    "RCA": page_rca,
    "CAPA": page_capa,
    "Demo Center": page_demo_center,
    "Help Center": page_help,
    "Konsistensi SOP": lambda: (_render_sop_page()),
    "Laporan": page_reports,
    "Quality Review": page_review,
    "Audit": page_audit,
    "Retrieval & Evaluasi": page_retrieval,
    "LLM Shadow": page_llm_shadow,
    "Pengaturan": page_settings,
}


def _render_sop_page() -> None:
    st.header("SOP Consistency")
    inv_id = require_investigation()
    if not inv_id:
        return
    sop = last_output(ARTIFACTS, "sop_consistency")
    if not sop:
        st.info("Belum ada hasil konsistensi SOP. Jalankan tahap SOP Consistency.")
        return
    data = sop.get("data") or {}
    md_badge(data.get("status"))
    st.caption("Advisory - bukan sertifikasi kepatuhan. Ketiadaan konflik bukan bukti kepatuhan penuh.")
    refs = data.get("sop_references") or []
    if refs:
        st.dataframe([{
            "SOP": r.get("sop_document_id"), "Versi": r.get("sop_version"),
            "Bagian": r.get("section"),
            "Kebutuhan": str(r.get("requirement_text"))[:120],
            "Evidence": ", ".join(r.get("evidence_ids") or []),
        } for r in refs], width="stretch", hide_index=True)
    else:
        st.info("Tidak ada referensi SOP yang ditemukan.")
    if data.get("conflicts"):
        for c in data["conflicts"]:
            st.warning(c)
    else:
        st.success("Tidak ada potensi konflik pada teks SOP yang ditemukan.")
    kv("Aksi diperiksa", ", ".join(data.get("checked_actions") or []) or "tidak ada")


try:
    PAGES[page]()
except Exception as exc:  # user-friendly error, no traceback in UI
    st.error("Terjadi kesalahan saat memuat halaman. Data mungkin tidak tersedia.")
    with st.expander("Detail teknis (aman, tanpa credential)"):
        st.code(str(exc)[:800], language=None)
