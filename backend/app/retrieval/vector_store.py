"""Qdrant: a server if QDRANT_URL is set, otherwise files inside the data folder."""
import atexit
import threading
import uuid

from qdrant_client import QdrantClient, models

from ..core import config

_client = None
_lock = threading.RLock()  # the on-disk client is shared between request threads


def client() -> QdrantClient:
    """One shared client: a Qdrant server if configured, else files on disk."""
    global _client
    if _client is None:
        _client = (QdrantClient(url=config.QDRANT_URL) if config.QDRANT_URL
                   else QdrantClient(path=str(config.DATA_DIR / "qdrant"),
                                     force_disable_check_same_thread=True))
        atexit.register(_client.close)  # avoids a noisy traceback on shutdown
    return _client


def stored_stamp(name: str) -> str:
    with _lock:
        if not client().collection_exists(name):
            return ""
        found, _ = client().scroll(name, limit=1)
        return found[0].payload.get("stamp", "") if found else ""


def replace(name: str, ids: list, vectors: list, stamp: str):
    with _lock:
        if client().collection_exists(name):
            client().delete_collection(name)
        client().create_collection(name, vectors_config=models.VectorParams(
            size=len(vectors[0]), distance=models.Distance.COSINE))
        for i in range(0, len(ids), 200):
            client().upsert(name, [models.PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{name}:{n}")), vector=vectors[n],
                payload={"sid": ids[n], "stamp": stamp}) for n in range(i, min(i + 200, len(ids)))])


def query(name: str, vector: list, limit: int = 30) -> list:
    """Symbol ids, best first, each listed once."""
    with _lock:
        hits = client().query_points(name, query=vector, limit=limit).points
    return list(dict.fromkeys(p.payload["sid"] for p in hits if p.score > 0.05))
