from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import IntegrityError

from ...core import security
from ...repositories import users
from ...schemas.requests import Credentials

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register")
def register(body: Credentials):
    try:
        user = users.create(body.email.lower(), security.hash_password(body.password))
    except IntegrityError:
        raise HTTPException(409, "Email already registered")
    return {"token": security.make_token(user.id)}


@router.post("/login")
def login(body: Credentials):
    user = users.by_email(body.email.lower())
    if not user or not security.check_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"token": security.make_token(user.id)}
