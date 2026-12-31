from fastapi import APIRouter, Depends

from ...agents import impact_agent
from ...services import history as git_history, risk as risk_score
from ...ingestion.analyzer import RepoIndex
from ..dependencies import index_of, symbol_or_404

router = APIRouter(prefix="/repos/{repo_id}", tags=["impact"])


@router.get("/impact")
def impact(symbol: str, index: RepoIndex = Depends(index_of)):
    return impact_agent.analyse(symbol_or_404(index, symbol), index.graph)


@router.get("/risk")
def risk(symbol: str, index: RepoIndex = Depends(index_of)):
    return risk_score.assess(symbol_or_404(index, symbol), index.graph, index.history)


@router.get("/history")
def history_summary(index: RepoIndex = Depends(index_of)):
    h = index.history
    if not h.get("available"):
        return {"available": False, "reason": h.get("reason", "")}
    return {"available": True, "commits": h["commits"], "authors": h["authors"], "newest": h["newest"],
            "oldest": h["oldest"], "shallow": h.get("shallow", False), "hot_files": git_history.hot_files(h)}
