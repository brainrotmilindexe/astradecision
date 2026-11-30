#!/usr/bin/env python3
"""Generate research exports for the latest snapshot."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database.session import SessionLocal, init_db  # noqa: E402
from app.services import analysis, exports  # noqa: E402

JOBS = [
    ("rankings", "csv", {}),
    ("dataset", "csv", {}),
    ("audit", "json", {}),
    ("research", "md", {}),
    ("reproducibility", "zip", {}),
]


def main() -> int:
    init_db()
    db = SessionLocal()
    try:
        snapshot = analysis.latest_snapshot(db)
        if snapshot is None:
            print(json.dumps({"error": "no completed snapshot"}, indent=2))
            return 2
        results = []
        for kind, fmt, extra in JOBS:
            artifact = exports.build_export(db, kind, fmt, {
                "snapshot_uid": snapshot.uid,
                "criteria": ["delta_v", "duration", "diameter"],
                "weights": {"delta_v": 1 / 3, "duration": 1 / 3, "diameter": 1 / 3},
                "normalization": "minmax",
                **extra,
            })
            results.append({
                "kind": kind,
                "file": artifact.filename,
                "path": artifact.path,
                "bytes": artifact.size_bytes,
            })
        print(json.dumps({"snapshot_uid": snapshot.uid, "exports": results}, indent=2))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
