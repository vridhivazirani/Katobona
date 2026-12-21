from collections.abc import Generator
import os

from fastapi import HTTPException, status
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

_db_url = settings.sqlalchemy_database_url if (settings.DATABASE_URL or settings.POSTGRES_URL) else ""
engine = create_engine(_db_url, **_engine_kwargs) if _db_url else None

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True) if engine else None


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    if SessionLocal is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not configured yet. Connect Neon/PostgreSQL (DATABASE_URL) in Vercel Storage.",
        )
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_pgvector_extension() -> None:
    if engine is None:
        return
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
