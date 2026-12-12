"""Database engine, session factory and initialisation.

The configured database is verified once, at import time, with a short connect
timeout. If a hosted PostgreSQL URL is configured but cannot be reached (wrong
password, paused project, network error), the application falls back to the
SQLite file on the persistent data volume instead of failing to start.

That fallback matters for availability: FastAPI runs ``init_db`` during startup,
and an unreachable database used to abort startup entirely, which left Render
with no healthy instance and made every page request hang until the proxy timed
out.
"""
from __future__ import annotations

import logging
import socket
from urllib.parse import urlsplit

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import DATA_DIR, DATABASE_URL

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


SQLITE_FALLBACK_URL = f"sqlite:///{DATA_DIR / 'astradecision.db'}"
# Keep startup bounded: a wrong password or a paused database must not hold the
# container for minutes while the platform waits for a health check.
CONNECT_TIMEOUT_SECONDS = 8


def _ipv4_hostaddr(url: str) -> str | None:
    """Resolve the PostgreSQL host to an IPv4 address, or return None.

    Some hosts (Neon among them) publish both A and AAAA records. Render
    containers have no IPv6 route, so libpq picks the IPv6 address first and
    fails with "Network is unreachable" before any password check runs. Giving
    libpq ``hostaddr`` pins the socket to IPv4 while ``host`` stays in the URL
    for the TLS server name.
    """
    try:
        host = urlsplit(url.replace("postgresql+psycopg://", "postgresql://")).hostname
        if not host:
            return None
        infos = socket.getaddrinfo(host, 5432, socket.AF_INET, socket.SOCK_STREAM)
        return infos[0][4][0] if infos else None
    except Exception:  # noqa: BLE001 - DNS trouble must not stop startup
        return None


def _probe(url: str) -> tuple[bool, str]:
    """Open one short-lived connection and run a trivial query."""
    try:
        import psycopg
    except Exception as exc:  # pragma: no cover - driver is pinned in requirements
        return False, f"psycopg unavailable: {exc}"
    plain = url.replace("postgresql+psycopg://", "postgresql://")
    connect_kwargs = {"connect_timeout": CONNECT_TIMEOUT_SECONDS}
    hostaddr = _ipv4_hostaddr(url)
    if hostaddr:
        connect_kwargs["hostaddr"] = hostaddr
    try:
        with psycopg.connect(plain, **connect_kwargs) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        return True, ""
    except Exception as exc:  # noqa: BLE001 - any failure means "do not use it"
        return False, f"{type(exc).__name__}: {exc}".strip().replace("\n", " ")[:240]


def _resolve_url(url: str) -> tuple[str, str | None]:
    """Return the URL to use, plus a warning message when a fallback happened."""
    if url.startswith("sqlite"):
        return url, None
    ok, error = _probe(url)
    if ok:
        return url, None
    warning = (
        "configured database is unreachable (%s); falling back to the SQLite file "
        "at %s so the service can start. Fix or remove DATABASE_URL to use PostgreSQL."
        % (error, SQLITE_FALLBACK_URL)
    )
    return SQLITE_FALLBACK_URL, warning


RESOLVED_DATABASE_URL, _FALLBACK_WARNING = _resolve_url(DATABASE_URL)
if _FALLBACK_WARNING:
    logger.warning(_FALLBACK_WARNING)

IS_SQLITE = RESOLVED_DATABASE_URL.startswith("sqlite")

HOSTADDR = None if IS_SQLITE else _ipv4_hostaddr(RESOLVED_DATABASE_URL)
if HOSTADDR:
    logger.info("postgres host resolved to IPv4 %s", HOSTADDR)

engine = create_engine(
    RESOLVED_DATABASE_URL,
    connect_args=(
        {"check_same_thread": False}
        if IS_SQLITE
        else {"connect_timeout": CONNECT_TIMEOUT_SECONDS, "hostaddr": HOSTADDR}
    ),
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
        # A catalogue ingest and a snapshot job both write. Wait for the lock
        # instead of failing the run with "database is locked".
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def init_db() -> None:
    from app import models  # noqa: F401  (registers metadata)

    Base.metadata.create_all(bind=engine)
    _add_missing_columns()


def database_info() -> dict:
    """Small, secret-free description of the active database (for logs/health)."""
    if IS_SQLITE:
        return {"backend": "sqlite", "url": RESOLVED_DATABASE_URL,
                "fallback_from_postgres": _FALLBACK_WARNING is not None}
    return {"backend": "postgresql", "url": "postgresql://<redacted>",
            "fallback_from_postgres": False}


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


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
