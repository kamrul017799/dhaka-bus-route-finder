from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from src.core.config import settings

# The engine manages the connections to PostgreSQL
engine = create_engine(settings.database_url, pool_pre_ping=True)

# A session = one conversation with the database
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """All database tables (models) will inherit from this."""
    pass


def get_db() -> Generator[Session, None, None]:
    """Give each request its own session, and always close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()