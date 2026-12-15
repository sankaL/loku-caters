from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from sqlalchemy.pool import NullPool

from config import settings


def get_database_url() -> str:
    # Auto-map postgresql:// to postgresql+pg8000:// so env URLs work as-is.
    database_url = settings.database_url
    if database_url.startswith("postgresql://") and "+pg8000" not in database_url:
        database_url = database_url.replace("postgresql://", "postgresql+pg8000://", 1)
    return database_url


def build_engine_kwargs(database_url: str) -> dict:
    # External poolers (Supabase Supavisor) manage connection pooling server-side.
    # NullPool closes DB sockets at the end of each request so idle TCP keepalives
    # do not prevent Railway App Sleeping and cold wakes never hit stale sockets.
    if database_url.startswith("postgresql"):
        return {"poolclass": NullPool}
    return {"pool_pre_ping": True}


_database_url = get_database_url()
engine = create_engine(_database_url, **build_engine_kwargs(_database_url))
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
