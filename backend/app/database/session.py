"""Database engine, session factory and initialisation."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
    # Hosted Postgres (e.g. Neon) may drop idle connections; check before use.
    pool_pre_ping=not IS_SQLITE,
    pool_recycle=300 if not IS_SQLITE else -1,
    future=True,
)

if IS_SQLITE:

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _record):  # pragma: no cover - driver hook
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def init_db() -> None:
    from app import models  # noqa: F401  (registers metadata)

    Base.metadata.create_all(bind=engine)
    _add_missing_columns()


def _add_missing_columns() -> None:
    """Apply nullable columns added after a database was first created.

    ``create_all`` never alters an existing table and the project ships no
    migration tool, so each post-hoc column is added idempotently here. Only
    nullable additions belong in this list.
    """
    with engine.begin() as conn:
        if IS_SQLITE:
            rows = conn.exec_driver_sql("PRAGMA table_info(export_artifacts)").fetchall()
            columns = {row[1] for row in rows}
            if columns and "content" not in columns:
                conn.exec_driver_sql("ALTER TABLE export_artifacts ADD COLUMN content BLOB")
        else:
            conn.exec_driver_sql(
                "ALTER TABLE export_artifacts ADD COLUMN IF NOT EXISTS content BYTEA"
            )


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
