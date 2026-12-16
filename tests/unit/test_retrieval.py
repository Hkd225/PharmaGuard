"""Unit tests — Hybrid Retrieval (master §B, §12.2).

Covers BM25 ranking, RRF fusion, FAISS vector index (roundtrip, dedup),
embedding backends, HybridRetriever provenance + version filtering,
Recall@K (master §12.2).
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from pharmaguard.domain.ids import sha256_of
from pharmaguard.domain.models import DocumentChunk
from pharmaguard.domain.settings import Settings
from pharmaguard.retrieval import (
    BM25Index,
    DeterministicHashEmbeddingBackend,
    HybridRetriever,
    OllamaEmbeddingBackend,
    VectorIndex,
    build_embedding_backend,
    calculate_recall,
    evaluate_retrieval,
    reciprocal_rank_fusion,
)


def _chunk(
    chunk_id: str,
    text: str,
    doc: str = "DOC-1",
    ver: str = "v1.0",
    idx: int = 0,
) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=chunk_id,
        document_id=doc,
        document_version=ver,
        chunk_index=idx,
        text=text,
        text_hash=sha256_of(text),
    )


class TestBM25Index:
    def test_ranked_by_relevance(self):
        idx = BM25Index()
        chunks = [
            _chunk("CH-1", "Deviation observed during Campaign C42 at 11:23"),
            _chunk("CH-2", "Weather was sunny today"),
            _chunk("CH-3", "Batch B-42 deviation noted in log"),
        ]
        idx.add_documents(chunks)
        # "c42" is rare (df=1, N=3) → positive BM25 score for CH-1 only.
        res = idx.retrieve("c42", 5)
        ids = [cid for cid, _s in res]
        assert ids[0] == "CH-1"
        assert res[0][1] > 0
        assert "CH-2" not in ids and "CH-3" not in ids

    def test_top_k(self):
        idx = BM25Index()
        idx.add_documents([_chunk(f"CH-{i}", "deviation text") for i in range(10)])
        assert len(idx.retrieve("deviation", 3)) == 3

    def test_zero_score_query_empty(self):
        idx = BM25Index()
        idx.add_documents([_chunk("CH-1", "alpha beta")])
        assert idx.retrieve("zzz-none", 5) == []

    def test_empty_index_empty(self):
        assert BM25Index().retrieve("deviation", 5) == []

    def test_add_is_idempotent(self):
        idx = BM25Index()
        chunks = [_chunk("CH-1", "deviation text")]
        idx.add_documents(chunks)
        idx.add_documents(chunks)
        res = idx.retrieve("deviation", 5)
        assert [cid for cid, _ in res] == ["CH-1"]


class TestRRF:
    def test_fusion_scores(self):
        fused = reciprocal_rank_fusion(
            [{"A": 1, "B": 2, "C": 3}, {"B": 1, "A": 2}], k=60
        )
        assert abs(fused["A"] - (1 / 61 + 1 / 62)) < 1e-12
        assert abs(fused["B"] - (1 / 62 + 1 / 61)) < 1e-12
        assert abs(fused["C"] - 1 / 63) < 1e-12

    def test_tie_is_deterministic(self):
        fused = reciprocal_rank_fusion([{"X": 1}], k=60)
        assert fused == {"X": pytest.approx(1 / 61)}

    def test_empty_rankings(self):
        assert reciprocal_rank_fusion([], k=60) == {}


class TestVectorIndex:
    def test_add_search_roundtrip(self):
        backend = DeterministicHashEmbeddingBackend(dim=32)
        vi = VectorIndex()
        vecs = backend.embed(["deviation text about campaign c42", "unrelated weather"])
        vi.add(["CH-1", "CH-2"], vecs)
        assert vi.size == 2
        res = vi.search(vecs[0], 1)
        assert res[0][0] == "CH-1"

    def test_dedup_by_chunk_id(self):
        backend = DeterministicHashEmbeddingBackend(dim=16)
        vi = VectorIndex()
        vecs = backend.embed(["some text"])
        vi.add(["CH-1"], vecs)
        vi.add(["CH-1"], vecs)
        assert vi.size == 1
        assert vi.chunk_ids == ["CH-1"]

    def test_empty_search(self):
        assert VectorIndex().search([0.0] * 8, 5) == []

    def test_persist_and_load(self, tmp_path):
        path = tmp_path / "faiss_index.faiss"
        id_map = tmp_path / "faiss_id_map.json"
        backend = DeterministicHashEmbeddingBackend(dim=16)
        vi = VectorIndex(path=path, id_map_path=id_map)
        vecs = backend.embed(["alpha", "beta"])
        vi.add(["CH-A", "CH-B"], vecs)
        vi.persist()
        vi2 = VectorIndex(path=path, id_map_path=id_map)
        assert vi2.size == 2
        assert vi2.chunk_ids == ["CH-A", "CH-B"]
        assert vi2.search(vecs[0], 1)[0][0] == "CH-A"


class TestEmbeddings:
    def test_deterministic_backend_is_stable(self):
        b = DeterministicHashEmbeddingBackend(dim=16)
        v1 = b.embed(["same text"])[0]
        v2 = b.embed(["same text"])[0]
        assert v1 == v2
        assert b.dim() == 16

    def test_deterministic_backend_different_texts_differ(self):
        b = DeterministicHashEmbeddingBackend(dim=16)
        assert b.embed(["text A"])[0] != b.embed(["text B"])[0]

    def test_build_embedding_backend_deterministic(self):
        s = Settings(llm_provider="deterministic")
        assert isinstance(build_embedding_backend(s), DeterministicHashEmbeddingBackend)

    def test_build_embedding_backend_ollama(self):
        s = Settings(llm_provider="ollama", llm_model="nomic-embed-text")
        assert isinstance(build_embedding_backend(s), OllamaEmbeddingBackend)


class TestRecallAtK:
    def test_perfect_recall(self):
        assert calculate_recall(["a", "b", "c"], ["a", "b"], 2) == 1.0

    def test_partial_recall(self):
        assert calculate_recall(["a", "b", "c"], ["a", "d"], 2) == 0.5

    def test_zero_recall(self):
        assert calculate_recall(["a", "b"], ["c"], 5) == 0.0

    def test_empty_retrieval_zero(self):
        assert calculate_recall([], ["a"], 5) == 0.0

    def test_invalid_inputs_rejected(self):
        with pytest.raises(ValueError):
            calculate_recall(["a"], ["a"], 0)
        with pytest.raises(ValueError):
            calculate_recall(["a"], [], 5)

    def test_evaluate_multiple_ks(self):
        # Recall@1 = 0.5 ("a" is in the top-1, "b" is not), Recall@2/3 = 1.0.
        assert evaluate_retrieval(["a", "b", "c"], ["a", "b"], [1, 2, 3]) == [
            (1, 0.5), (2, 1.0), (3, 1.0),
        ]


class TestHybridRetriever:
    def _retriever(self) -> HybridRetriever:
        # Deterministic mode — no network/LLM for PoC tests (master §7).
        return HybridRetriever(Settings(llm_provider="deterministic"))

    def test_retrieve_returns_provenance(self, db_session):
        from pharmaguard.storage.sqlite import save_document_chunks

        chunks = [
            _chunk("CH-1", "Deviation observed during Campaign C42 at 11:23 UTC.", idx=0),
            _chunk("CH-2", "Weather was sunny today", idx=1),
        ]
        save_document_chunks(db_session, chunks)
        retriever = self._retriever()
        results = retriever.retrieve("deviation campaign", db_session, limit=5)
        assert len(results) >= 1
        for r in results:
            assert r.chunk_id in {"CH-1", "CH-2"}
            assert r.document_id == "DOC-1"
            assert r.document_version == "v1.0"
            assert r.rrf_score > 0  # from the vector signal (master §B provenance)
            assert r.retrieval_mode == "rrf"
            assert r.query_id
        assert retriever.bm25_index.size == 2

    def test_version_filtering(self, db_session):
        from pharmaguard.storage.sqlite import save_document_chunks

        chunks = [
            _chunk("CH-1", "deviation text", doc="DOC-1", ver="v1.0", idx=0),
            _chunk("CH-2", "deviation text", doc="DOC-1", ver="v2.0", idx=1),
        ]
        save_document_chunks(db_session, chunks)
        retriever = self._retriever()
        res = retriever.retrieve("deviation", db_session, document_versions={"v1.0"}, limit=10)
        assert {r.chunk_id for r in res} == {"CH-1"}
        assert len(retriever.retrieve("deviation", db_session, limit=10)) == 2

    def test_document_id_filtering(self, db_session):
        from pharmaguard.storage.sqlite import save_document_chunks

        save_document_chunks(db_session, [_chunk("CH-1", "deviation text", idx=0)])
        retriever = self._retriever()
        res = retriever.retrieve("deviation", db_session, document_ids={"DOC-OTHER"}, limit=10)
        assert res == []

    def test_limit_applies(self, db_session):
        from pharmaguard.storage.sqlite import save_document_chunks

        chunks = [_chunk(f"CH-{i}", f"deviation text {i}", idx=i) for i in range(6)]
        save_document_chunks(db_session, chunks)
        retriever = self._retriever()
        assert len(retriever.retrieve("deviation", db_session, limit=2)) == 2

    def test_load_from_db_idempotent(self, db_session):
        from pharmaguard.storage.sqlite import save_document_chunks

        save_document_chunks(db_session, [_chunk("CH-1", "deviation text", idx=0)])
        retriever = self._retriever()
        assert retriever.load_from_db(db_session) == 1
        assert retriever.load_from_db(db_session) == 1
        assert retriever.bm25_index.size == 1
