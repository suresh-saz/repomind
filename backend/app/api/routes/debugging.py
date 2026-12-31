from fastapi import APIRouter, Depends, HTTPException

from ...agents import debugging_agent, impact_agent
from ...execution import patch_manager, test_runner
from ...ingestion.analyzer import RepoIndex
from ...models import Repo
from ...repositories import proposals
from ...schemas.requests import Change, Suggest, Trace
from ..dependencies import index_of, owned, symbol_or_404

router = APIRouter(prefix="/repos/{repo_id}", tags=["debugging"])


@router.post("/debug")
def debug(body: Trace, index: RepoIndex = Depends(index_of)):
    return debugging_agent.analyse(body.trace, index.graph)


@router.post("/suggest")
def suggest(body: Suggest, index: RepoIndex = Depends(index_of)):
    s = index.graph.symbols[symbol_or_404(index, body.symbol)]
    try:
        return {"path": s.path, "old": s.source, "new": patch_manager.suggest(s.source, body.problem)}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/proposals")
def create_proposal(body: Change, repo: Repo = Depends(owned), index: RepoIndex = Depends(index_of)):
    try:
        diff = patch_manager.propose(index.root, body.path, body.old, body.new)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    tests = impact_agent.tests_for_file(body.path, index.graph)
    p = proposals.create(repo_id=repo.id, path=body.path, old=body.old, new=body.new, diff=diff, tests=tests)
    return {"id": p.id, "diff": diff, "tests": tests, "status": p.status}


@router.post("/proposals/{pid}/approve")
def approve(pid: int, repo: Repo = Depends(owned), index: RepoIndex = Depends(index_of)):
    """The only place repository code is executed, and only after this explicit call."""
    p = proposals.get(pid)
    if not p or p.repo_id != repo.id:
        raise HTTPException(404, "Proposal not found")
    if not proposals.claim(pid):
        raise HTTPException(409, "Proposal was already approved")
    try:
        result = test_runner.run_tests(index.root, p.path, p.old, p.new, p.tests)
    except Exception as exc:
        result = {"status": "error", "output": str(exc)[:500]}
    proposals.finish(pid, result)
    return result
