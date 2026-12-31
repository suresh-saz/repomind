"""Text to vectors: a local model (default), a hosted API, or word hashing."""
import hashlib
import logging
import math
import re
from collections import Counter

import httpx

from ..core import config

log = logging.getLogger("repomind")
HASH_DIM = 512
STOP = {"the", "a", "an", "is", "are", "how", "does", "do", "what", "where", "in", "of", "to",
        "and", "or", "it", "self", "def", "return", "this", "when", "work", "which", "for"}


def tokens(text: str):
    """createOrder / create_order -> ['create', 'order']"""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    words = re.findall(r"[a-z]+|\d+", text.lower())
    words = [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words]  # tiny stemmer
    return [w for w in words if w not in STOP and len(w) > 1]


def hash_embed(text: str):
    vec = [0.0] * HASH_DIM
    for tok, n in Counter(tokens(text)).items():
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        vec[h % HASH_DIM] += (1 if (h >> 64) & 1 else -1) * (1 + math.log(n))
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


_local = None
status = {"mode": "hash", "note": ""}  # what is really in use, shown in the app


def _local_model():
    global _local
    if _local is None:
        try:
            from fastembed import TextEmbedding
            _local = TextEmbedding(config.LOCAL_EMBED_MODEL, cache_dir=str(config.DATA_DIR / "models"))
        except Exception as exc:  # not installed, or first download failed
            _local = False
            status["note"] = f"Semantic model unavailable ({type(exc).__name__}); matching words only."
            log.warning(status["note"])
    return _local


def embedder_name():
    """Which embedder will really be used. Part of the stamp, so vector sizes never mix."""
    if config.EMBEDDINGS == "api" and config.EMBED_MODEL and config.EMBED_BASE_URL:
        return f"api: {config.EMBED_MODEL}"
    if config.EMBEDDINGS == "local" and _local_model():
        return f"local: {config.LOCAL_EMBED_MODEL}"
    return "hash"


def embed(texts, query=False):
    if config.EMBEDDINGS == "api" and config.EMBED_MODEL and config.EMBED_BASE_URL:
        status["mode"] = f"api: {config.EMBED_MODEL}"
        out = []
        for i in range(0, len(texts), 64):
            r = httpx.post(f"{config.EMBED_BASE_URL.rstrip('/')}/embeddings", timeout=60,
                           headers={"Authorization": f"Bearer {config.EMBED_API_KEY}"},
                           json={"model": config.EMBED_MODEL,
                                 "input": [t[:6000] for t in texts[i:i + 64]]})
            r.raise_for_status()
            out += [d["embedding"] for d in r.json()["data"]]
        return out
    model = _local_model() if config.EMBEDDINGS == "local" else False
    if model:
        status["mode"] = f"local: {config.LOCAL_EMBED_MODEL}"
        vectors = model.query_embed(texts) if query else model.embed([t[:4000] for t in texts])
        return [v.tolist() for v in vectors]
    status["mode"] = "hash"
    return [hash_embed(t) for t in texts]
