"""BM25 retrieval engine over curated NightOwl documentation (Task I)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from rank_bm25 import BM25Okapi, BM25Plus

from ai.knowledge_builder import load_knowledge_base

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "did", "do", "does",
    "for", "from", "how", "i", "in", "is", "it", "me", "not", "of", "on", "or",
    "our", "should", "the", "this", "to", "use", "used", "was", "we", "what",
    "when", "where", "which", "who", "why", "will", "with",
}

DOMAIN_SYNONYMS: dict[str, list[str]] = {
    "itt": ["intention", "treat", "assigned"],
    "aov": ["basket", "average", "order", "value"],
    "sla": ["promised", "time", "minutes"],
    "ci": ["confidence", "interval", "uncertainty"],
    "margin": ["contribution", "net", "revenue"],
    "profit": ["contribution", "operating"],
    "empty": ["zero", "order", "store", "night"],
    "novelty": ["decay", "weekly", "persistence"],
    "wape": ["backtest", "forecast", "accuracy", "error"],
    "idle": ["availability", "shift", "rider"],
    "cancels": ["cancellation", "cancelled"],
    "duplicates": ["duplicate", "dedup", "q10"],
    "utc": ["timestamp", "timezone", "ist", "q11"],
    "refunds": ["refund", "partial", "full", "q09"],
}


def tokenize(text: str, expand_aliases: bool = False) -> list[str]:
    raw_tokens = re.findall(r"[a-z0-9_]+", text.lower())
    out = [t for t in raw_tokens if len(t) > 1 and t not in STOPWORDS]
    if expand_aliases:
        extra: list[str] = []
        for t in out:
            if t in DOMAIN_SYNONYMS:
                extra.extend(DOMAIN_SYNONYMS[t])
        out.extend(extra)
    return out


@dataclass(frozen=True)
class RetrievalHit:
    chunk_id: str
    doc_path: str
    section_heading: str
    content: str
    score: float
    metric_ids: list[str]
    source_priority: int


class BM25Retriever:
    """BM25Okapi retriever with small-corpus IDF safeguard (BM25Plus fallback) & min-score gate."""

    def __init__(self, chunks: list[dict[str, Any]] | None = None, min_score: float = 1.2) -> None:
        self.chunks = chunks if chunks is not None else load_knowledge_base()
        self.min_score = min_score
        # Include heading + content (heading repeated twice to reward section matches)
        self._corpus_tokens = [
            tokenize(f"{c['section_heading']} {c['section_heading']} {c['content']}")
            for c in self.chunks
        ]
        # Audit safeguard from Phase 0: standard BM25Okapi IDF collapses to 0 when N<=2
        self._small_corpus = len(self.chunks) < 5
        if self._corpus_tokens:
            self._bm25 = BM25Plus(self._corpus_tokens) if self._small_corpus else BM25Okapi(self._corpus_tokens)
        else:
            self._bm25 = None

    @property
    def backend_name(self) -> str:
        return "BM25Plus (small-corpus IDF guard)" if self._small_corpus else "BM25Okapi"

    def search(
        self,
        query: str,
        top_k: int = 3,
        min_score: float | None = None,
        allowed_docs: tuple[str, ...] | None = None,
    ) -> list[RetrievalHit]:
        if not self._bm25 or not self.chunks:
            return []
        q_tokens = tokenize(query, expand_aliases=True)
        if not q_tokens:
            return []
        scores = self._bm25.get_scores(q_tokens)
        threshold = self.min_score if min_score is None else min_score

        ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
        hits: list[RetrievalHit] = []
        for idx, sc in ranked:
            c = self.chunks[idx]
            if allowed_docs and c["doc_path"] not in allowed_docs:
                continue
            # Slight priority bonus for primary authoritative docs/primers
            adj_score = float(sc) + (0.35 if c.get("source_priority", 2) == 1 else 0.0)
            if float(sc) <= 0.0 or adj_score < threshold:
                continue
            hits.append(
                RetrievalHit(
                    chunk_id=c["chunk_id"],
                    doc_path=c["doc_path"],
                    section_heading=c["section_heading"],
                    content=c["content"],
                    score=round(adj_score, 3),
                    metric_ids=list(c.get("metric_ids", [])),
                    source_priority=int(c.get("source_priority", 2)),
                )
            )
            if len(hits) >= top_k:
                break
        return hits
