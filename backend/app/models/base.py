"""PostgreSQL in production (DATABASE_URL), SQLite by default for easy setup."""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from ..core import config

config.DATA_DIR.mkdir(parents=True, exist_ok=True)
engine = create_engine(config.DATABASE_URL)
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass
