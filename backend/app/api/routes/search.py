from fastapi import APIRouter, Depends

from ...ingestion.analyzer import RepoIndex
from ..dependencies import index_of

router = APIRouter(prefix="/repos/{repo_id}", tags=["search"])


@router.get("/search")
def search(q: str, index: RepoIndex = Depends(index_of)):
    g = index.graph
    return [{**g.ref(s), "source": g.symbols[s].source} for s in index.search.search(q, 8)]
