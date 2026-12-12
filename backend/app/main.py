"""FastAPI application entry point."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    routes_analysis,
    routes_candidates,
    routes_catalog,
    routes_data,
    routes_experiments,
    routes_explore,
    routes_exports,
    routes_knowledge,
    routes_intelligence,
    routes_pipeline,
    routes_profiles,
    routes_reports,
    routes_research,
    routes_scenarios,
    routes_tracker,
)
from app.core.config import (
    APP_VERSION,
    AUTO_ACQUIRE,
    AUTO_ACQUIRE_PARAMS,
    CORS_ORIGINS,
    STATIC_DIR,
)
from app.core.logging import configure_logging, get_logger
from app.database.session import database_info, init_db
from app.services import horizons, jobs

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    info = database_info()
    logger.info(
        "database backend: %s%s",
        info["backend"],
        " (fallback: configured PostgreSQL was unreachable)" if info.get("fallback_from_postgres") else "",
    )
    database_ready = True
    try:
        init_db()
    except Exception:  # noqa: BLE001 - never block startup on a database error
        database_ready = False
        logger.exception(
            "database initialisation failed; the API starts, but data endpoints may fail"
        )
    logger.info("KHAGOLANVESH API v%s ready", APP_VERSION)
    if database_ready:
        # A job thread dies with its instance and stays "running" in the table,
        # which would block the next run of the same kind. Clear those first.
        jobs.reap_stale_jobs()
    if AUTO_ACQUIRE and database_ready:
        _seed_if_empty()
        _seed_catalog_if_empty()
    try:
        yield
    finally:
        # Do not leave Horizons lookups running after an orderly shutdown.
        horizons.shutdown()


app = FastAPI(
    title="KHAGOLANVESH API",
    version=APP_VERSION,
    description=(
        "Near-Earth asteroid mission intelligence: reproducible data acquisition from NASA/JPL "
        "NHATS and SBDB, multi-criteria decision analysis, Pareto optimisation, Monte Carlo weight "
        "sensitivity and statistical comparison."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' data: https://fonts.gstatic.com; "
        "img-src 'self' data: blob:; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'"
    ),
}


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    return response

for router in (
    routes_data.router,
    routes_catalog.router,
    routes_explore.router,
    routes_knowledge.router,
    routes_intelligence.router,
    routes_experiments.router,
    routes_candidates.router,
    routes_analysis.router,
    routes_profiles.router,
    routes_pipeline.router,
    routes_exports.router,
    routes_scenarios.router,
    routes_reports.router,
    routes_research.router,
    routes_tracker.router,
):
    app.include_router(router, prefix="/api")


def _seed_if_empty() -> None:
    """Queue a first acquisition when a new instance has no completed snapshot."""
    from app.api.routes_pipeline import launch
    from app.database.session import SessionLocal
    from app.models import Snapshot

    db = SessionLocal()
    try:
        has_data = db.query(Snapshot).filter(Snapshot.status == "complete").first() is not None
    finally:
        db.close()
    if has_data:
        return
    try:
        uid = launch("acquire", dict(AUTO_ACQUIRE_PARAMS))
        logger.info("empty dataset: queued initial acquisition job %s", uid)
    except Exception:  # noqa: BLE001 - startup must not fail because of seeding
        logger.exception("could not queue initial acquisition")


def _seed_catalog_if_empty() -> None:
    """Queue the broad NEO catalogue ingest when a new instance has none.

    The catalogue is a separate dataset from the NHATS research population, so
    it has its own first-run seed. It runs in a background thread: the site is
    usable immediately and the catalogue appears when the ingest completes.
    """
    from app.database.session import SessionLocal
    from app.services import neo_catalog

    db = SessionLocal()
    try:
        if neo_catalog.latest_catalog(db) is not None:
            return
    finally:
        db.close()
    try:
        state = neo_catalog.start_refresh(SessionLocal)
        logger.info("no NEO catalogue present: background ingest started (%s)", state.get("started"))
    except Exception:  # noqa: BLE001 - startup must not fail because of seeding
        logger.exception("could not start the NEO catalogue ingest")


if (STATIC_DIR / "index.html").is_file():
    if (STATIC_DIR / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        """Serve the built SPA, falling back to index.html for client routes."""
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json")):
            raise HTTPException(status_code=404, detail="not found")
        static_root = STATIC_DIR.resolve()
        if full_path:
            candidate = (static_root / full_path).resolve()
            if candidate.is_file() and static_root in candidate.parents:
                return FileResponse(candidate)
        return FileResponse(static_root / "index.html")
else:

    @app.get("/")
    def root():
        return {
            "app": "KHAGOLANVESH",
            "version": APP_VERSION,
            "api": "/api",
            "docs": "/docs",
        }
