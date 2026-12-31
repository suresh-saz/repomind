from fastapi import APIRouter, Depends

from ...ingestion.analyzer import RepoIndex
from ..dependencies import index_of, symbol_or_404

router = APIRouter(prefix="/repos/{repo_id}", tags=["analysis"])


@router.get("/symbols")
def symbols(index: RepoIndex = Depends(index_of)):
    return [index.graph.ref(s) for s in sorted(index.graph.symbols)]

@router.get("/source")
def source(symbol: str, index: RepoIndex = Depends(index_of)):
    s = index.graph.symbols[symbol_or_404(index, symbol)]
    return {"path": s.path, "source": s.source}


@router.get("/trace")
def trace(symbol: str, index: RepoIndex = Depends(index_of)):
    symbol_or_404(index, symbol)
    return {"start": index.graph.ref(symbol), "steps": index.graph.walk(symbol, "down")}
