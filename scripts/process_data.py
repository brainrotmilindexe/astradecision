#!/usr/bin/env python3
"""Rebuild the cleaned candidate table from the stored raw payloads.

This is an offline reproducibility check: it re-runs matching and cleaning on the
verbatim raw JSON of the latest snapshot and compares the result with the rows
already persisted in the database.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import PROCESSED_DIR  # noqa: E402
from app.database.session import SessionLocal, init_db  # noqa: E402
from app.models import Asteroid  # noqa: E402
from app.services import analysis, cleaning  # noqa: E402


def main() -> int:
    init_db()
    db = SessionLocal()
    try:
        snapshot = analysis.latest_snapshot(db)
        if snapshot is None:
            print("no completed snapshot")
            return 2
        nhats_path = ROOT / (snapshot.raw_nhats_path or "")
        sbdb_path = ROOT / (snapshot.raw_sbdb_path or "")
        if not nhats_path.exists() or not sbdb_path.exists():
            print("raw payload files are missing; re-acquire the dataset")
            return 2
        nhats_payload = json.loads(nhats_path.read_text(encoding="utf-8"))
        sbdb_payload = json.loads(sbdb_path.read_text(encoding="utf-8"))
        fields = sbdb_payload["fields"]
        sbdb_rows = [dict(zip(fields, values)) for values in sbdb_payload["data"]]
        built = cleaning.match_and_build(nhats_payload.get("data") or [], sbdb_rows)
        output = PROCESSED_DIR / f"candidates_{snapshot.uid}.json"
        output.write_text(
            json.dumps({"validation": built["validation"], "candidates": built["candidates"]}, indent=1, default=str),
            encoding="utf-8",
        )
        persisted = db.query(Asteroid).filter(Asteroid.snapshot_id == snapshot.id).count()
        print(json.dumps({
            "snapshot_uid": snapshot.uid,
            "raw_nhats": str(nhats_path.relative_to(ROOT)),
            "raw_sbdb": str(sbdb_path.relative_to(ROOT)),
            "rebuilt_records": len(built["candidates"]),
            "persisted_records": persisted,
            "counts_match": persisted == len(built["candidates"]),
            "matched": built["validation"]["matched_records"],
            "eligible": built["validation"]["eligible_records"],
            "excluded": built["validation"]["excluded_records"],
            "output": str(output.relative_to(ROOT)),
        }, indent=2))
        return 0 if persisted == len(built["candidates"]) else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
