"""Database engine, session factory, and schema initialization helpers."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from src.config import get_settings
from src.db.models import Base


def build_engine(database_url: Optional[str] = None) -> Engine:
    """Create a SQLAlchemy engine for SQLite or PostgreSQL."""
    url = database_url or get_settings().database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, echo=False, future=True, connect_args=connect_args)


def create_session_factory(engine: Optional[Engine] = None) -> sessionmaker[Session]:
    """Create a configured SQLAlchemy sessionmaker."""
    eng = engine or build_engine()
    return sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)


def _ensure_additive_columns(engine: Engine) -> None:
    """Safely add new nullable columns to existing tables without breaking legacy DBs."""
    inspector = inspect(engine)
    if not inspector.has_table("interventions"):
        return
    existing = {col["name"] for col in inspector.get_columns("interventions")}
    alters: list[str] = []
    if "action_owner" not in existing:
        alters.append("ALTER TABLE interventions ADD COLUMN action_owner VARCHAR(128)")
    if "due_date" not in existing:
        col_type = "DATETIME" if engine.dialect.name == "sqlite" else "TIMESTAMP WITH TIME ZONE"
        alters.append(f"ALTER TABLE interventions ADD COLUMN due_date {col_type}")
    if alters:
        with engine.begin() as conn:
            for stmt in alters:
                conn.execute(text(stmt))


def init_db(engine: Optional[Engine] = None) -> Engine:
    """Create all database tables if they do not exist and apply safe additive columns."""
    eng = engine or build_engine()
    Base.metadata.create_all(bind=eng)
    _ensure_additive_columns(eng)
    return eng


@contextmanager
def session_scope(database_url: Optional[str] = None) -> Iterator[Session]:
    """Context manager yielding a transactional database session."""
    engine = build_engine(database_url)
    factory = create_session_factory(engine)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
