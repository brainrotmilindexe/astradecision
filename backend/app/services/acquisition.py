"""Dataset acquisition pipeline: retrieve, snapshot, match, clean, persist."""
from __future__ import annotations

import gc
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import (
    APP_VERSION,
    DEFAULT_POPULATION_PARAMS,
    NHATS_API,
    RAW_DIR,
    SBDB_NEO_FIELDS,
    SBDB_QUERY_API,
)
from app.core.logging import get_logger
from app.models import Asteroid, Snapshot
from app.services import cleaning, nhats, sbdb
from app.services.http_client import write_raw_json

logger = get_logger(__name__)

ProgressFn = "callable(stage: str, pct: float, message: str, log: str | None) -> None"

MODEL_COLUMNS = {c.name for c in Asteroid.__table__.columns} - {"id", "snapshot_id"}


def check_connectivity() -> dict:
    """Probe both public APIs with small, documented queries."""
    health = {}
    for name, call in (
        ("nhats", lambda: nhats.fetch_summary({"dv": 4, "dur": 450, "stay": 8})),
        ("sbdb", lambda: sbdb.fetch_json_probe()),
    ):
        started = time.perf_counter()
        try:
            result = call()
            health[name] = {
                "ok": True,
                "latency_ms": int((time.perf_counter() - started) * 1000),
                "version": result.version,
                "source": result.source,
                "retrieved_at": result.retrieved_at,
                "checksum_sha256": result.checksum,
                "records": len(result.payload.get("data") or []) if isinstance(result.payload, dict) else None,
                "endpoint": result.url,
            }
        except Exception as exc:  # noqa: BLE001 - reported to the operator
            health[name] = {
                "ok": False,
                "latency_ms": int((time.perf_counter() - started) * 1000),
                "error": str(exc),
                "endpoint": NHATS_API if name == "nhats" else SBDB_QUERY_API,
            }
    return health


def acquire_snapshot(db: Session, params: dict | None = None, progress=None) -> Snapshot:
    """Run the full acquisition pipeline and return the persisted snapshot.

    The raw payloads are written verbatim before any transformation so the
    snapshot can always be regenerated independently of this codebase.
    """
    query = {**DEFAULT_POPULATION_PARAMS, **(params or {})}
    progress = progress or (lambda *args, **kwargs: None)
    started = time.perf_counter()

    snapshot = Snapshot(
        status="running",
        nhats_endpoint=NHATS_API,
        nhats_params=query,
        sbdb_endpoint=SBDB_QUERY_API,
        sbdb_params={"fields": SBDB_NEO_FIELDS, "sb-kind": "a", "sb-group": "neo"},
        software_version=APP_VERSION,
        transformation_log=[],
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    log: list[dict] = []

    def record(stage: str, message: str, **extra) -> None:
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "stage": stage,
            "message": message,
            **extra,
        }
        log.append(entry)
        snapshot.transformation_log = list(log)
        db.commit()
        progress(stage, entry.get("progress", 0), message, message)

    try:
        record("connectivity", "Probing NASA/JPL NHATS and SBDB endpoints", progress=3)
        health = check_connectivity()

        record("nhats_retrieval", f"Requesting NHATS summary with {query}", progress=8)
        summary = nhats.fetch_summary(query)
        nhats_rows = summary.payload.get("data") or []
        record(
            "nhats_retrieval",
            f"NHATS returned {len(nhats_rows)} candidate records (API v{summary.version})",
            progress=22,
            checksum=summary.checksum,
        )

        record("sbdb_retrieval", "Requesting SBDB NEO physical-property table", progress=26)
        sbdb_result = sbdb.fetch_neo_population(SBDB_NEO_FIELDS)
        sbdb_rows = sbdb.population_rows(sbdb_result)
        record(
            "sbdb_retrieval",
            f"SBDB returned {len(sbdb_rows)} NEO records (API v{sbdb_result.version})",
            progress=42,
            checksum=sbdb_result.checksum,
        )
        # Keep only the small values needed later: both raw payloads together are
        # tens of megabytes, and holding them through matching pushes a 512 MB
        # instance over its limit once the wide population is in memory.
        nhats_count = len(nhats_rows)
        sbdb_count = len(sbdb_rows)
        nhats_version = summary.version
        sbdb_version = sbdb_result.version
        nhats_meta = summary.meta()
        sbdb_meta = sbdb_result.meta()

        record("raw_snapshot", "Writing verbatim raw API responses", progress=46)
        raw_dir = RAW_DIR / snapshot.uid
        nhats_path = raw_dir / "nhats_summary.json"
        sbdb_path = raw_dir / "sbdb_neo_population.json"
        nhats_checksum = write_raw_json(nhats_path, summary.payload)
        sbdb_checksum = write_raw_json(sbdb_path, sbdb_result.payload)
        request_manifest = {
            "snapshot_uid": snapshot.uid,
            "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
            "software_version": APP_VERSION,
            "requests": [summary.meta(), sbdb_result.meta()],
        }
        (raw_dir / "requests.json").write_text(json.dumps(request_manifest, indent=2), encoding="utf-8")
        snapshot.raw_nhats_path = str(nhats_path.relative_to(RAW_DIR.parent.parent))
        snapshot.raw_sbdb_path = str(sbdb_path.relative_to(RAW_DIR.parent.parent))
        snapshot.checksum = hashlib.sha256(
            f"{nhats_checksum}:{sbdb_checksum}".encode("utf-8")
        ).hexdigest()
        db.commit()
        # Raw payloads are on disk now; drop them before the match runs.
        summary = None
        sbdb_result = None
        gc.collect()

        record("matching", "Matching NHATS designations against SBDB identifiers", progress=52)
        built = cleaning.match_and_build(nhats_rows, sbdb_rows)
        validation = built["validation"]
        candidates = built["candidates"]
        exclusions = built["exclusions"]
        del built, nhats_rows, sbdb_rows
        gc.collect()

        record(
            "cleaning",
            f"Built {len(candidates)} candidate records; "
            f"{validation['excluded_records']} excluded for missing core criteria",
            progress=64,
        )
        record("validation", "Validating ranges, duplicates and missing-data policy", progress=70)

        db.query(Asteroid).filter(Asteroid.snapshot_id == snapshot.id).delete()
        rows = [
            {**{k: v for k, v in candidate.items() if k in MODEL_COLUMNS}, "snapshot_id": snapshot.id}
            for candidate in candidates
        ]
        del candidates
        gc.collect()
        # Bulk mappings skip one ORM instance per candidate (~7,000 objects for
        # the wide population), which is the difference between fitting in
        # 512 MB and being killed during the first seed.
        db.bulk_insert_mappings(Asteroid, rows)
        db.commit()
        record("persistence", f"Persisted {len(rows)} candidate rows", progress=84)
        del rows
        gc.collect()

        snapshot.nhats_count = nhats_count
        snapshot.sbdb_count = sbdb_count
        snapshot.matched_count = validation["matched_records"]
        snapshot.eligible_count = validation["eligible_records"]
        snapshot.excluded_count = validation["excluded_records"]
        snapshot.duplicate_count = validation["duplicates_removed"]
        snapshot.nhats_version = nhats_version
        snapshot.sbdb_version = sbdb_version
        snapshot.validation_report = validation
        snapshot.exclusion_log = exclusions
        snapshot.source_health = {"checks": health, "nhats": nhats_meta, "sbdb": sbdb_meta}
        snapshot.status = "complete"
        snapshot.completed_at = datetime.now(timezone.utc)
        snapshot.transformation_log = list(log) + [
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "stage": "complete",
                "message": "Snapshot committed and immutable",
                "progress": 100,
            }
        ]
        db.commit()
        db.refresh(snapshot)
        progress("complete", 100, "Snapshot committed", f"Snapshot {snapshot.uid} complete")
        logger.info("snapshot %s complete in %.1fs", snapshot.uid, time.perf_counter() - started)
        return snapshot
    except Exception as exc:
        snapshot.status = "failed"
        snapshot.validation_report = {"error": str(exc)}
        snapshot.completed_at = datetime.now(timezone.utc)
        snapshot.transformation_log = list(log) + [
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "stage": "failed",
                "message": str(exc),
            }
        ]
        db.commit()
        logger.exception("acquisition failed")
        raise
