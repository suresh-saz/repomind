from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile

from ...core import config
from ...ingestion import clone
from ...models import User
from ...repositories import repos
from ...schemas.requests import GitHubRepo
from ...services import indexing
from ..dependencies import current_user

router = APIRouter(tags=["repositories"])


@router.get("/repos")
def list_repos(user: User = Depends(current_user)):
    return [{"id": r.id, "name": r.name, "status": r.status, "detail": r.detail}
            for r in repos.owned_by(user.id)]


@router.post("/repos", status_code=202)
def upload(jobs: BackgroundTasks, file: UploadFile = File(...), user: User = Depends(current_user)):
    data = file.file.read(config.MAX_ZIP_BYTES + 1)
    if len(data) > config.MAX_ZIP_BYTES:
        raise HTTPException(413, f"ZIP is larger than {config.MAX_ZIP_BYTES // 2**20} MB")
    repo_id = indexing.new_repo(user.id, file.filename or "repo.zip")
    (indexing.repo_dir(repo_id) / "upload.zip").write_bytes(data)
    jobs.add_task(indexing.index_job, repo_id)
    return {"id": repo_id, "status": "queued"}


@router.post("/repos/github", status_code=202)
def from_github(body: GitHubRepo, jobs: BackgroundTasks, user: User = Depends(current_user)):
    try:
        owner, name = clone.parse_github_url(body.url)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    repo_id = indexing.new_repo(user.id, f"{owner}/{name}")
    jobs.add_task(indexing.index_job, repo_id, body.url)
    return {"id": repo_id, "status": "queued"}
