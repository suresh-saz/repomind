"""Password hashing and login tokens. No database or web code here."""
import hashlib
import hmac
import secrets
import time

import jwt

from . import config


def hash_password(password: str, salt: str = "") -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000)
    return f"{salt}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    return hmac.compare_digest(hash_password(password, stored.split("$")[0]), stored)


def make_token(user_id: int) -> str:
    return jwt.encode({"sub": str(user_id), "exp": int(time.time()) + 8 * 3600},
                      config.JWT_SECRET, algorithm="HS256")


def read_token(token: str) -> int:
    """User id from a valid token; raises jwt.PyJWTError, KeyError or ValueError otherwise."""
    return int(jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])["sub"])
