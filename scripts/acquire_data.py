#!/usr/bin/env python3
"""Run the full NASA/JPL acquisition pipeline from the command line.

Usage:
    python scripts/acquire_data.py [--dv 6] [--dur 360] [--stay 8] [--launch 2020-2045]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database.session import SessionLocal, init_db  # noqa: E402
from app.services.acquisition import acquire_snapshot  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Acquire a reproducible NASA/JPL dataset snapshot")
    parser.add_argument("--dv", type=int, default=6)
    parser.add_argument("--dur", type=int, default=360)
    parser.add_argument("--stay", type=int, default=8)
    parser.add_argument("--launch", type=str, default="2020-2045")
    args = parser.parse_args()
    init_db()
    db = SessionLocal()
    try:
        snapshot = acquire_snapshot(
            db,
            {"dv": args.dv, "dur": args.dur, "stay": args.stay, "launch": args.launch},
            lambda stage, pct, message, log=None: print(f"[{pct:5.1f}%] {stage}: {message}"),
        )
        print(json.dumps({
            "snapshot_uid": snapshot.uid,
            "status": snapshot.status,
            "nhats_records": snapshot.nhats_count,
            "sbdb_records": snapshot.sbdb_count,
            "matched": snapshot.matched_count,
            "eligible": snapshot.eligible_count,
            "excluded": snapshot.excluded_count,
            "raw_nhats": snapshot.raw_nhats_path,
            "raw_sbdb": snapshot.raw_sbdb_path,
            "checksum": snapshot.checksum,
        }, indent=2))
        return 0 if snapshot.status == "complete" else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
