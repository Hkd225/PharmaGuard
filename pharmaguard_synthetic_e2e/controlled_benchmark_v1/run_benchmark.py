"""Run the frozen retrieval benchmark against the REAL HybridRetriever.

Environment must be isolated: --data-dir is used as PHARMAGUARD_DATA_DIR before
any pharmaguard import. Results include observed and fixed-k precision so a
short result list cannot be disguised as high precision.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def args():
    p = argparse.ArgumentParser()
    p.add_argument("--level", choices=["medium", "large", "stress"], required=True)
    p.add_argument("--data-dir", required=True)
    p.add_argument("--out", required=True)
    return p.parse_args()


a = args()
os.environ["PHARMAGUARD_DATA_DIR"] = a.data_dir
os.environ["PHARMAGUARD_LLM_PROVIDER"] = os.environ.get("BENCH_LLM_PROVIDER", "deterministic")
os.environ["PHARMAGUARD_LLM_BASE_URL"] = "http://127.0.0.1:1"
os.environ["PHARMAGUARD_ENVIRONMENT"] = "test"

import sys  # noqa: E402
sys.path.insert(0, str(ROOT / "src"))

import verify_hashes  # noqa: E402
from pharmaguard.domain.enums import DocumentStatus, DocumentType  # noqa: E402
from pharmaguard.domain.ids import sha256_of  # noqa: E402
from pharmaguard.domain.models import Document, DocumentChunk, DocumentVersion  # noqa: E402
from pharmaguard.ingestion.chunker import chunk_documents  # noqa: E402
from pharmaguard.retrieval import HybridRetriever  # noqa: E404
from pharmaguard.storage.sqlite import (  # noqa: E402
    get_settings, init_db, save_document, save_document_chunks, session_scope,
)
from sqlalchemy import text  # noqa: E402


def metrics(ranked: List[str], relevant: set, k: int) -> Dict[str, Any]:
    top = ranked[:k]
    hits = sum(1 for d in top if d in relevant)
    return {
        f"observed_precision_at_{k}": round(hits / len(top), 4) if top else None,
        f"fixed_k_precision_at_{k}": round(hits / k, 4),
        f"recall_at_{k}": round(hits / len(relevant), 4) if relevant else None,
        "returned": len(top),
        "relevant_found": hits,
        "relevant_total": len(relevant),
    }


def main() -> int:
    hashes = json.loads((HERE / "dataset_hashes.json").read_text(encoding="utf-8"))
    if verify_hashes.main() != 0:
        print("FATAL: frozen dataset hashes changed — comparison invalid")
        return 2

    docs = json.loads((HERE / "documents.json").read_text(encoding="utf-8"))
    queries = json.loads((HERE / "queries.json").read_text(encoding="utf-8"))
    ground = json.loads((HERE / "ground_truth.json").read_text(encoding="utf-8"))
    gt_by_q = {g["query_id"]: g for g in ground}
    manifest = json.loads((HERE / "benchmark_manifest.json").read_text(encoding="utf-8"))
    selected = [d for d in docs if a.level in d["levels"]]

    init_db()
    with session_scope() as session:
        for d in selected:
            text_value = d["text"]
            dv = DocumentVersion(
                document_id=d["document_id"], version="v1.0",
                status=DocumentStatus.DRAFT, title=d["title"],
                doc_type=getattr(DocumentType, d["doc_type"].upper(), DocumentType.OTHER),
                source_path=f"benchmark/{d['name']}", storage_path=f"benchmark/{d['name']}",
                sha256=sha256_of(text_value), byte_size=len(text_value.encode("utf-8")),
            )
            save_document(session, Document(
                document_id=d["document_id"], name=d["name"], title=d["title"],
                doc_type=dv.doc_type, owner_role="qa_investigator",
                versions=[dv], status=DocumentStatus.DRAFT,
            ))
            chunks = chunk_documents(
                d["document_id"], "v1.0", None, text_value,
                chunk_size=manifest["chunk_size"], overlap=manifest["overlap"],
            )
            save_document_chunks(session, chunks)

    with session_scope() as s:
        paths = [str(r[2]) for r in s.execute(text("PRAGMA database_list")).fetchall() if r[2]]
    prod = any("pharmaguard-ai/data/pharmaguard.db" in p.replace("\\", "/").lower() for p in paths)
    if prod:
        print("FATAL: production database connected")
        return 3

    retriever = HybridRetriever()
    rows: List[Dict[str, Any]] = []
    with session_scope() as session:
        for q in queries:
            relevant = set(gt_by_q[q["query_id"]]["expected_relevant_document_ids"])
            t0 = time.time()
            results = retriever.retrieve(q["query_text"], session, limit=10)
            latency = time.time() - t0
            ranked: List[str] = []
            for r in results:
                if r.document_id not in ranked:
                    ranked.append(r.document_id)
            row = {
                "query_id": q["query_id"],
                "scenario_id": q["scenario_id"],
                "query_text": q["query_text"],
                "latency": round(latency, 4),
                "ranked_documents": ranked,
                "chunks_returned": len(results),
            }
            row.update(metrics(ranked, relevant, 5))
            row.update(metrics(ranked, relevant, 10))
            mrr = next((round(1 / i, 4) for i, d in enumerate(ranked, 1) if d in relevant), 0.0)
            row["mrr"] = mrr
            rows.append(row)

    summary = {
        k: round(sum(r[k] for r in rows if r[k] is not None) / len(rows), 4)
        for k in [
            "observed_precision_at_5", "fixed_k_precision_at_5", "recall_at_5",
            "observed_precision_at_10", "fixed_k_precision_at_10", "recall_at_10",
            "mrr", "latency",
        ]
    }
    out = {
        "level": a.level,
        "dataset_hashes": hashes,
        "hash_check": "PASS",
        "documents": len(selected),
        "provider": "deterministic",
        "embedding": "DeterministicHashEmbeddingBackend (non-semantic)",
        "rows": rows,
        "summary": summary,
    }
    Path(a.out).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(a.level, "summary:", summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
