"""Keyword (BM25) and vector search, merged by Reciprocal Rank Fusion."""
import hashlib
import math
from collections import Counter

from . import embeddings, vector_store
from .chunker import make_chunks
from .embeddings import tokens


class SearchIndex:
    def __init__(self, repo_id, symbols):
        self.chunks = make_chunks(symbols)
        self.ids = [sid for sid, _ in self.chunks]
        texts = [t for _, t in self.chunks]
        self.docs = [Counter(tokens(t)) for t in texts]
        self.df = Counter(tok for d in self.docs for tok in d)
        self.avg = sum(sum(d.values()) for d in self.docs) / max(len(self.docs), 1)
        self.name = f"repo_{repo_id}"
        if not texts:
            return
        # re-embed only when the code or the embedding model changed
        self.embedder = embeddings.embedder_name()
        embeddings.status["mode"] = self.embedder
        stamp = hashlib.sha256("\0".join([self.embedder, *texts]).encode()).hexdigest()
        if vector_store.stored_stamp(self.name) != stamp:
            vector_store.replace(self.name, self.ids, embeddings.embed(texts), stamp)

    def vector_rank(self, query):
        return vector_store.query(self.name, embeddings.embed([query], query=True)[0])

    def _bm25(self, query):
        n, scores = len(self.docs), []
        for sid, doc in zip(self.ids, self.docs):
            length, score = sum(doc.values()), 0.0
            for t in set(tokens(query)):
                if doc[t]:
                    idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                    score += idf * doc[t] * 2.5 / (doc[t] + 1.5 * (0.25 + 0.75 * length / self.avg))
            if score > 0:
                scores.append((score, sid))
        return list(dict.fromkeys(sid for _, sid in sorted(scores, reverse=True)))

    def search(self, query, limit=6, mode="hybrid"):
        if not self.ids or not query.strip():
            return []
        ranked = []
        if mode in ("hybrid", "keyword"):
            ranked.append(self._bm25(query)[:20])
        # Hashed vectors only repeat the keyword signal, noisily: on the benchmark they made
        # hybrid worse than keywords alone. So hybrid fuses real embeddings only.
        if mode == "vector" or (mode == "hybrid" and self.embedder != "hash"):
            ranked.append(self.vector_rank(query)[:20])
        fused = Counter()
        for results in ranked:  # Reciprocal Rank Fusion
            for rank, sid in enumerate(results):
                fused[sid] += 1 / (60 + rank)
        return [sid for sid, _ in fused.most_common(limit)]
