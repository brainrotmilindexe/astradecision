"""Application configuration for KHAGOLANVESH.

All values are environment-overridable so the same code runs in local
development, CI and a deployed environment without modification.
"""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "KHAGOLANVESH"
APP_VERSION = "1.0.0"
MODEL_VERSION = "mcda-1.0.0"

# backend/app/core/config.py -> project root
ROOT = Path(__file__).resolve().parents[3]


def env(name: str, default: str = "") -> str:
    """Read a deployment setting under either brand name.

    The deployed service, Dockerfile and render.yaml still use the original
    ASTRADECISION_* names. The KHAGOLANVESH_* names are accepted for new
    installations. The original name wins so an existing deployment keeps its
    data directory and static files after the rebrand.
    """
    return (
        os.getenv(f"ASTRADECISION_{name}")
        or os.getenv(f"KHAGOLANVESH_{name}")
        or default
    )


DATA_DIR = Path(env("DATA_DIR", str(ROOT / "data")))

RAW_DIR = DATA_DIR / "raw"
SNAPSHOT_DIR = DATA_DIR / "snapshots"
PROCESSED_DIR = DATA_DIR / "processed"
ANALYSIS_DIR = DATA_DIR / "analysis"
EXPORT_DIR = DATA_DIR / "exports"
for _d in (DATA_DIR, RAW_DIR, SNAPSHOT_DIR, PROCESSED_DIR, ANALYSIS_DIR, EXPORT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

def _normalise_database_url(url: str) -> str:
    """Accept the URL forms providers hand out and use the psycopg driver."""
    url = url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


DATABASE_URL = _normalise_database_url(
    os.getenv("DATABASE_URL", f"sqlite:///{DATA_DIR / 'astradecision.db'}")
)

# Built frontend served by the API in the container image. Empty/absent means
# the app runs API-only (local development uses the Vite dev server instead).
STATIC_DIR = Path(env("STATIC_DIR", str(ROOT / "frontend" / "dist")))

# When set, a freshly provisioned instance with no completed snapshot queues
# one acquisition at startup so a new deployment is never left without data.
AUTO_ACQUIRE = env("AUTO_ACQUIRE", "").strip().lower() in {"1", "true", "yes"}

NHATS_API = "https://ssd-api.jpl.nasa.gov/nhats.api"

# NASA NeoWs tracker. DEMO_KEY is the documented public fallback and is
# aggressively rate-limited; set NASA_API_KEY for normal use.
NASA_API_KEY = os.getenv("NASA_API_KEY", "DEMO_KEY")
SBDB_API = "https://ssd-api.jpl.nasa.gov/sbdb.api"
SBDB_QUERY_API = "https://ssd-api.jpl.nasa.gov/sbdb_query.api"

# Documented, reproducible population query. All parameters are recorded in the
# snapshot so results can be regenerated exactly.
DEFAULT_POPULATION_PARAMS: dict[str, object] = {
    "dv": 6,
    "dur": 360,
    "stay": 8,
    "launch": "2020-2045",
}

# Wide research population loaded by the automatic first-run seed, matching the
# published 7,000+ object snapshot rather than the narrow interactive default.
AUTO_ACQUIRE_PARAMS: dict[str, object] = {
    "dv": 12,
    "dur": 450,
    "stay": 8,
    "launch": "2020-2045",
}

SBDB_NEO_FIELDS = [
    "full_name",
    "pdes",
    "H",
    "diameter",
    "albedo",
    "class",
    "condition_code",
    "spkid",
    "pha",
]

HTTP_TIMEOUT_SECONDS = float(env("HTTP_TIMEOUT", "60"))
HTTP_MAX_RETRIES = int(env("HTTP_RETRIES", "4"))
HTTP_USER_AGENT = env(
    "USER_AGENT",
    "KHAGOLANVESH/1.0 (academic research; contact: local-operator)",
)
CORS_ORIGINS = [
    o.strip()
    for o in env(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173",
    ).split(",")
    if o.strip()
]

# Generated exports are stored in the database, so only the newest few are kept.
# Older rows (and their files, when present) are pruned after each new export.
EXPORT_RETENTION_COUNT = int(os.getenv("EXPORT_RETENTION_COUNT", "50"))

# Monte Carlo hard safety limits (validated again in the API layer).
MONTE_CARLO_MIN_SIMS = 100
MONTE_CARLO_MAX_SIMS = 50000
DEFAULT_SIMULATIONS = 10000
DEFAULT_SEED = 20261129
