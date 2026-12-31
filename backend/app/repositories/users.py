from sqlalchemy import select

from ..models import Session, User


def create(email: str, password_hash: str) -> User:
    with Session() as db:
        user = User(email=email, password_hash=password_hash)
        db.add(user)
        db.commit()
        return user


def by_email(email: str):
    with Session() as db:
        return db.scalar(select(User).where(User.email == email))


def get(user_id: int):
    with Session() as db:
        return db.get(User, user_id)


def first_id():
    from sqlalchemy import func
    with Session() as db:
        return db.scalar(select(func.min(User.id)))
