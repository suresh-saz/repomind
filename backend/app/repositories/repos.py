from sqlalchemy import select

from ..models import Repo, Session


def create(owner_id: int, name: str) -> int:
    with Session() as db:
        repo = Repo(owner_id=owner_id, name=name[:200])
        db.add(repo)
        db.commit()
        return repo.id


def get(repo_id: int):
    with Session() as db:
        return db.get(Repo, repo_id)


def owned_by(owner_id: int):
    with Session() as db:
        return db.scalars(select(Repo).where(Repo.owner_id == owner_id).order_by(Repo.id)).all()


def set_status(repo_id: int, status: str, detail: dict):
    with Session() as db:
        repo = db.get(Repo, repo_id)
        repo.status, repo.detail = status, detail
        db.commit()
