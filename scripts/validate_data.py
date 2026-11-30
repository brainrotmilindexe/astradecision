#!/usr/bin/env python3
"""Re-validate the latest snapshot directly from stored candidate rows."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database.session import SessionLocal, init_db  # noqa: E402
from app.models import Asteroid, Snapshot  # noqa: E402
from app.services import analysis, cleaning  # noqa: E402


def main() -> int:
    init_db()
    db = SessionLocal()
    try:
        snapshot = analysis.latest_snapshot(db)
        if snapshot is None:
            print(json.dumps({"error": "no completed snapshot"}, indent=2))
            return 2
        asteroids = db.query(Asteroid).filter(Asteroid.snapshot_id == snapshot.id).all()
        failures = []
        for asteroid in asteroids:
            if not asteroid.des:
                failures.append({"id": asteroid.id, "issue": "missing designation"})
            for field in ("min_dv_km_s", "min_dv_duration_days"):
                value = getattr(asteroid, field)
                if value is None:
                    failures.append({"des": asteroid.des, "issue": f"missing core value {field}"})
            if asteroid.diameter_km is not None and not (0 < asteroid.diameter_km < 2000):
                failures.append({"des": asteroid.des, "issue": "diameter outside physical range"})
            if asteroid.occ is not None and not (0 <= asteroid.occ <= 9):
                failures.append({"des": asteroid.des, "issue": "OCC outside 0-9"})
            if asteroid.completeness < 0 or asteroid.completeness > 1:
                failures.append({"des": asteroid.des, "issue": "completeness out of range"})
        report = {
            "snapshot_uid": snapshot.uid,
            "status": snapshot.status,
            "records": len(asteroids),
            "eligible": sum(1 for a in asteroids if not a.exclusion_reason),
            "failures": len(failures),
            "failure_examples": failures[:25],
            "missing_by_field": {
                field: sum(1 for a in asteroids if getattr(a, field) is None)
                for field in cleaning.AUDITED_FIELDS
            },
            "duplicate_designations": len({a.des for a in asteroids}) != len(asteroids),
            "checksum": snapshot.checksum,
        }
        print(json.dumps(report, indent=2))
        return 0 if not failures else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
