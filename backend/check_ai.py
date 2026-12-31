"""Check your .env settings:  python check_ai.py"""
from app.core import config
from app.retrieval import embeddings
from app.services import llm

print("Semantic search:", embeddings.embedder_name(), embeddings.status["note"])
if not llm.available():
    raise SystemExit("AI answers: OFF. Set LLM_BASE_URL and LLM_MODEL in backend/.env")
try:
    reply = llm.complete("Evidence [E1]: x = 2 + 2\nWhat is x? Answer in one line.")
    print(f"AI answers: OK ({config.LLM_MODEL}) -> {reply.strip()[:200]}")
except Exception as exc:
    raise SystemExit(f"AI answers: FAILED, {llm.explain(exc)}")
