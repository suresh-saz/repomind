"""Who is calling, and may they touch this repository?"""
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..core import security
from ..ingestion.analyzer import RepoIndex
from ..models import Repo, User
from ..repositories import repos, users
from ..services import indexing

bearer = HTTPBearer()


def current_user(cred: HTTPAuthorizationCredentials = Depends(bearer)) -> User:
    try:
        user_id = security.read_token(cred.credentials)
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired token")
    user = users.get(user_id)
    if not user:
        raise HTTPException(401, "Unknown user")
    return user


def owned(repo_id: int, user: User = Depends(current_user)) -> Repo:
    repo = repos.get(repo_id)
    if not repo or repo.owner_id != user.id:
        raise HTTPException(404, "Repository not found")
    return repo


def index_of(repo: Repo = Depends(owned)) -> RepoIndex:
    if repo.status != "ready":
        raise HTTPException(409, f"Repository is {repo.status}")
    return indexing.load(repo.id)


def symbol_or_404(index, symbol):
    if symbol not in index.graph.symbols:
        raise HTTPException(404, "Unknown symbol")
    return symbol
