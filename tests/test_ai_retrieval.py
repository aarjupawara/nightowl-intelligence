"""Tests for BM25 knowledge retrieval, small-corpus IDF safeguard, and citations."""

from __future__ import annotations

from ai.retrieval import BM25Retriever


def test_bm25_core_methodology_hits() -> None:
    ret = BM25Retriever()
    assert len(ret.chunks) >= 20
    cases = [
        ("What is contribution margin?", "PRIMER-CONTRIB-MARGIN"),
        ("Why did we use ITT?", "PRIMER-ITT"),
        ("Why are empty store-nights included?", "PRIMER-EMPTY-STORE-NIGHTS"),
        ("Why did we choose moving average?", "PRIMER-MOVING-AVG"),
        ("What is a confidence interval?", "PRIMER-CI"),
        ("Why can we not infer rider availability?", "PRIMER-RIDER-LIMIT"),
    ]
    for q, exp_id in cases:
        hits = ret.search(q, top_k=3)
        assert hits, f"Expected hits for {q!r}"
        assert hits[0].chunk_id == exp_id
        assert hits[0].doc_path.startswith("docs/")


def test_bm25_small_corpus_idf_guard() -> None:
    tiny = [
        {"chunk_id": "T1", "doc_path": "docs/a.md", "section_heading": "Night", "content": "night contribution margin formula", "metric_ids": [], "source_priority": 1},
        {"chunk_id": "T2", "doc_path": "docs/b.md", "section_heading": "Day", "content": "day contribution margin formula", "metric_ids": [], "source_priority": 1},
    ]
    ret = BM25Retriever(chunks=tiny, min_score=0.1)
    assert "BM25Plus" in ret.backend_name
    hits = ret.search("contribution margin", top_k=2)
    assert len(hits) == 2


def test_bm25_empty_retrieval_for_unrelated_query() -> None:
    ret = BM25Retriever()
    hits = ret.search("zxqvm nebula quasars astrophysics", top_k=3)
    assert hits == []
