from fastapi import APIRouter, Depends

from ...agents import graph as agent
from ...core import config
from ...models import User
from ...retrieval import embeddings
from ...schemas.requests import Question
from ...services import llm
from ..dependencies import current_user, index_of
from ...ingestion.analyzer import RepoIndex

router = APIRouter(tags=["chat"])


@router.post("/repos/{repo_id}/ask")
def ask(body: Question, index: RepoIndex = Depends(index_of)):
    return agent.ask(body.question, index)


@router.get("/config")
def settings(user: User = Depends(current_user)):
    return {"ai": llm.available(), "model": config.LLM_MODEL if llm.available() else "", "provider": config.LLM_PROVIDER,
            "embeddings": embeddings.status, "local_runner": config.ALLOW_UNSAFE_LOCAL_RUNNER}
