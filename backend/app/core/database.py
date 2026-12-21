from collections.abc import Generator
import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings


settings = get_settings()

_engine_kwargs: dict = {
    "pool_pre_ping": True,
    "future": True,
}
if os.environ.get("VERCEL"):
    # Serverless Functions work best with NullPool against a pooled Postgres endpoint (e.g., Neon -pooler)
    _engine_kwargs["poolclass"] = NullPool

engine = create_engine(
    settings.sqlalchemy_database_url,
    **_engine_kwargs,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_pgvector_extension() -> None:
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
