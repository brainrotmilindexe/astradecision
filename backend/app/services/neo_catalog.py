"""Broad near-Earth object catalogue: retrieval, validation, storage, query.

Purpose
-------
KHAGOLANVESH originally ingested only the narrow NHATS mission-target
population (a few thousand objects that satisfy a delta-v/duration envelope).
This module adds the second, independent data domain: the full SBDB near-Earth
object catalogue, used for exploration of orbital and physical properties.

The two domains stay separate on purpose:

* ``Snapshot`` / ``Asteroid``  -> frozen NHATS research population (scored,
  Pareto-analysed, reported in the research package). Never modified here.
* ``CatalogSnapshot`` / ``NeoObject`` -> broad SBDB catalogue. Never scored.

Data handling rules
-------------------
* Published values are stored verbatim; derived values (orbital group, period
  in years) are stored beside them, and a disagreement between the published
  class and the group derived from the elements is flagged, not hidden.
* Missing values stay NULL with the field name listed in ``missing_fields``.
* A failed or partial retrieval never produces a complete-looking snapshot: the
  snapshot is marked ``failed`` and the error is stored.
"""
from __future__ import annotations

import hashlib
import json
import math
import statistics
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import httpx
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from app.core.config import APP_VERSION, DATA_DIR
from app.models import CatalogSnapshot, NeoObject

SBDB_QUERY_ENDPOINT = "https://ssd-api.jpl.nasa.gov/sbdb_query.api"

#: Fields requested from the JPL SBDB query API. Every field is a documented
#: API field name; see https://ssd-api.jpl.nasa.gov/doc/sbdb_query.html.
QUERY_FIELDS: tuple[str, ...] = (
    "spkid",
    "pdes",
    "name",
    "class",
    "H",
    "diameter",
    "albedo",
    "a",
    "e",
    "i",
    "om",
    "w",
    "ma",
    "q",
    "ad",
    "per",
    "epoch",
    "condition_code",
    "pha",
)

QUERY_PARAMS: dict[str, str] = {"sb-group": "neo"}

CATALOG_DIR = DATA_DIR / "catalog"
CATALOG_DIR.mkdir(parents=True, exist_ok=True)

#: JPL orbit-class codes mapped to the group names used by the literature.
PUBLISHED_CLASS_TO_GROUP = {
    "APO": "Apollo",
    "AMO": "Amor",
    "ATE": "Aten",
    "IEO": "Atira",
}

#: Definitions used to derive the group from the elements (JPL/CNEOS wording):
#:   Atira  Q < 0.983 AU                  (orbit entirely inside Earth's)
#:   Aten   a < 1.0 AU and Q > 0.983 AU
#:   Apollo a >= 1.0 AU and q <= 1.017 AU
#:   Amor   1.017 AU < q < 1.3 AU
EARTH_PERIHELION_AU = 0.983
EARTH_APHELION_AU = 1.017
AMOR_OUTER_AU = 1.3

GROUP_ORDER = ("Apollo", "Amor", "Aten", "Atira", "Other")

AU_KM = 149_597_870.7
DAY_S = 86_400.0

_refresh_lock = threading.Lock()
_refresh_state: dict[str, Any] = {"running": False, "started_at": None, "finished_at": None,
                                  "error": None, "uid": None}


# --------------------------------------------------------------------------- #
# Scientific helpers (unit-tested)
# --------------------------------------------------------------------------- #
def classify_orbit_group(a_au: float | None, q_au: float | None, ad_au: float | None,
                         published_class: str | None = None) -> str:
    """Return the near-Earth group implied by the osculating elements.

    Falls back to the published JPL class when an element is missing, and to
    ``Other`` when neither is available.
    """
    if a_au is not None and q_au is not None and ad_au is not None:
        if ad_au < EARTH_PERIHELION_AU:
            return "Atira"
        if a_au < 1.0 and ad_au > EARTH_PERIHELION_AU:
            return "Aten"
        if a_au >= 1.0 and q_au <= EARTH_APHELION_AU:
            return "Apollo"
        if EARTH_APHELION_AU < q_au < AMOR_OUTER_AU:
            return "Amor"
    return PUBLISHED_CLASS_TO_GROUP.get((published_class or "").upper(), "Other")


def orbital_period_years(a_au: float | None, period_days: float | None) -> float | None:
    """Period in years.

    Prefers the JPL-reported sidereal period in days. If that is absent but the
    semi-major axis is known, applies Kepler's third law for a body orbiting the
    Sun: P[yr] = a[AU]^1.5 (heliocentric, two-body approximation).
    """
    if period_days is not None and period_days > 0:
        return period_days / 365.25
    if a_au is not None and a_au > 0:
        return a_au ** 1.5
    return None


def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _to_int(value: Any) -> int | None:
    number = _to_float(value)
    return int(number) if number is not None else None


def _to_bool(value: Any) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"y", "yes", "true", "1"}:
        return True
    if text in ("n", "no", "false", "0"):
        return False
    return None


def full_name_for(pdes: str, name: str | None) -> str:
    """Human-readable label: ``(433) Eros`` when named, else the designation."""
    if name:
        return f"({pdes}) {name}"
    return pdes


# --------------------------------------------------------------------------- #
# Retrieval
# --------------------------------------------------------------------------- #
def fetch_catalog_payload(timeout: float = 180.0) -> dict:
    """Download the full NEO catalogue from the JPL SBDB query API.

    Raises ``RuntimeError`` on transport errors or a non-JSON payload, so a
    caller can never mistake a failure for an empty catalogue.
    """
    params = {"fields": ",".join(QUERY_FIELDS), **QUERY_PARAMS}
    with httpx.Client(timeout=timeout, follow_redirects=True,
                      headers={"User-Agent": f"KHAGOLANVESH/{APP_VERSION} (catalogue ingestion)"}) as client:
        response = client.get(SBDB_QUERY_ENDPOINT, params=params)
    if response.status_code != 200:
        raise RuntimeError(
            f"SBDB query failed with HTTP {response.status_code}: {response.text[:200]}"
        )
    try:
        payload = response.json()
    except json.JSONDecodeError as exc:  # pragma: no cover - defensive
        raise RuntimeError(f"SBDB query returned non-JSON content: {exc}") from exc
    if "data" not in payload or "fields" not in payload:
        raise RuntimeError(f"SBDB response is missing data/fields: {str(payload)[:200]}")
    return payload


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def parse_payload(payload: dict) -> tuple[list[dict], dict]:
    """Validate raw SBDB rows into catalogue records.

    Returns ``(records, report)``. The report counts every rejection reason, so
    a partial dataset is visible as partial instead of silently smaller.
    """
    fields: list[str] = list(payload.get("fields") or [])
    rows: Iterable[list] = payload.get("data") or []
    index = {name: position for position, name in enumerate(fields)}

    def value(row: list, key: str) -> Any:
        position = index.get(key)
        if position is None or position >= len(row):
            return None
        return row[position]

    records: list[dict] = []
    seen: set[str] = set()
    reasons = {
        "missing_spkid": 0,
        "missing_designation": 0,
        "non_numeric_elements": 0,
        "invalid_semi_major_axis": 0,
        "invalid_eccentricity": 0,
        "invalid_inclination": 0,
        "invalid_perihelion": 0,
        "duplicate_spkid": 0,
    }

    for row in rows:
        spkid = _to_int(value(row, "spkid"))
        pdes = (str(value(row, "pdes")) if value(row, "pdes") is not None else "").strip()
        if spkid is None:
            reasons["missing_spkid"] += 1
            continue
        if not pdes:
            reasons["missing_designation"] += 1
            continue
        a = _to_float(value(row, "a"))
        e = _to_float(value(row, "e"))
        inc = _to_float(value(row, "i"))
        q = _to_float(value(row, "q"))
        ad = _to_float(value(row, "ad"))
        if None in (a, e, inc, q):
            reasons["non_numeric_elements"] += 1
            continue
        if a <= 0:
            reasons["invalid_semi_major_axis"] += 1
            continue
        if not (0.0 <= e < 1.0):
            reasons["invalid_eccentricity"] += 1
            continue
        if not (0.0 <= inc <= 180.0):
            reasons["invalid_inclination"] += 1
            continue
        if q <= 0:
            reasons["invalid_perihelion"] += 1
            continue
        key = str(spkid)
        if key in seen:
            reasons["duplicate_spkid"] += 1
            continue
        seen.add(key)

        name = value(row, "name")
        name = str(name).strip() if name not in (None, "") else None
        published_class = (str(value(row, "class")) if value(row, "class") is not None else "").strip()
        group = classify_orbit_group(a, q, ad, published_class)
        expected = PUBLISHED_CLASS_TO_GROUP.get(published_class.upper())
        diameter = _to_float(value(row, "diameter"))
        if diameter is not None and diameter <= 0:
            diameter = None
        albedo = _to_float(value(row, "albedo"))
        if albedo is not None and not (0 < albedo <= 1):
            albedo = None
        period_days = _to_float(value(row, "per"))

        missing = [field for field, field_value in (
            ("diameter_km", diameter), ("albedo", albedo), ("h_mag", _to_float(value(row, "H"))),
            ("condition_code", _to_int(value(row, "condition_code"))),
        ) if field_value is None]

        records.append({
            "spkid": key,
            "pdes": pdes,
            "name": name,
            "full_name": full_name_for(pdes, name),
            "orbit_class": published_class or None,
            "orbit_group": group,
            "class_mismatch": bool(expected and expected != group),
            "pha": _to_bool(value(row, "pha")),
            "epoch_jd": _to_float(value(row, "epoch")),
            "a_au": a,
            "e": e,
            "i_deg": inc,
            "om_deg": _to_float(value(row, "om")),
            "w_deg": _to_float(value(row, "w")),
            "ma_deg": _to_float(value(row, "ma")),
            "q_au": q,
            "ad_au": ad,
            "period_days": period_days,
            "period_years": orbital_period_years(a, period_days),
            "h_mag": _to_float(value(row, "H")),
            "diameter_km": diameter,
            "diameter_source": "sbdb_published" if diameter is not None else "unavailable",
            "albedo": albedo,
            "condition_code": _to_int(value(row, "condition_code")),
            "missing_fields": missing,
            "data_source": "NASA/JPL SBDB",
        })

    report = {
        "received_rows": len(list(rows)),
        "accepted_rows": len(records),
        "rejected_rows": sum(reasons.values()),
        "rejection_reasons": reasons,
    }
    return records, report


def _histogram(values: list[float], edges: list[float]) -> dict:
    """Bin values into fixed edges and count anything beyond the last edge.

    Outliers are counted explicitly rather than clamped into the last bin, so a
    chart can never imply that 38 objects at 50-350 AU are typical Amors.
    """
    counts = [0] * (len(edges) - 1)
    overflow = 0
    for value in values:
        for position in range(len(edges) - 1):
            if edges[position] <= value < edges[position + 1]:
                counts[position] += 1
                break
        else:
            if value == edges[-1]:
                counts[-1] += 1
            elif value > edges[-1]:
                overflow += 1
            elif value < edges[0]:
                counts[0] += 1
    return {"edges": edges, "counts": counts, "overflow": overflow}


def compute_statistics(records: list[dict]) -> dict:
    """Population statistics computed from the stored records (no estimates)."""
    groups = {name: 0 for name in GROUP_ORDER}
    for record in records:
        groups[record["orbit_group"]] = groups.get(record["orbit_group"], 0) + 1
    diameters = [r["diameter_km"] for r in records if r["diameter_km"] is not None]
    semimajor = [r["a_au"] for r in records if r["a_au"] is not None]
    ecc = [r["e"] for r in records if r["e"] is not None]
    incl = [r["i_deg"] for r in records if r["i_deg"] is not None]
    perihelion = [r["q_au"] for r in records if r["q_au"] is not None]
    aphelion = [r["ad_au"] for r in records if r["ad_au"] is not None]

    def summary(values: list[float]) -> dict:
        if not values:
            return {"count": 0}
        ordered = sorted(values)
        return {
            "count": len(ordered),
            "min": ordered[0],
            "median": statistics.median(ordered),
            "max": ordered[-1],
            "mean": statistics.fmean(ordered),
        }

    return {
        "object_count": len(records),
        "by_group": groups,
        "pha_count": sum(1 for r in records if r["pha"] is True),
        "diameter_available": len(diameters),
        "diameter_coverage": round(len(diameters) / len(records), 6) if records else 0.0,
        "albedo_available": sum(1 for r in records if r["albedo"] is not None),
        "named_objects": sum(1 for r in records if r["name"]),
        "class_mismatches": sum(1 for r in records if r["class_mismatch"]),
        "with_condition_code": sum(1 for r in records if r["condition_code"] is not None),
        "extreme_semimajor_axis": sum(1 for r in records if (r["a_au"] or 0) > 10),
        "hyperbolic_like_eccentricity": sum(1 for r in records if (r["e"] or 0) > 0.99),
        "a_au": summary(semimajor),
        "e": summary(ecc),
        "i_deg": summary(incl),
        "q_au": summary(perihelion),
        "ad_au": summary(aphelion),
        "diameter_km": summary(diameters),
        "histograms": {
            "a_au": _histogram(semimajor, [0.0, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0]),
            "e": _histogram(ecc, [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]),
            "i_deg": _histogram(incl, [0.0, 5.0, 10.0, 15.0, 20.0, 30.0, 45.0, 60.0, 90.0, 180.0]),
        },
        "units": {"a_au": "AU", "q_au": "AU", "ad_au": "AU", "e": "dimensionless",
                  "i_deg": "degrees", "diameter_km": "km"},
    }


# --------------------------------------------------------------------------- #
# Storage
# --------------------------------------------------------------------------- #
def _checksum(records: list[dict]) -> str:
    digest = hashlib.sha256()
    for record in sorted(records, key=lambda r: int(r["spkid"])):
        digest.update(f"{record['spkid']}|{record['a_au']}|{record['e']}|{record['i_deg']}|"
                      f"{record['q_au']}|{record['ad_au']}\n".encode())
    return digest.hexdigest()


def _stored_path(raw_path: Path | None) -> str | None:
    """Project-relative path for provenance, without failing on unusual roots."""
    if raw_path is None:
        return None
    try:
        return str(raw_path.resolve().relative_to(DATA_DIR.resolve().parent))
    except ValueError:
        return str(raw_path)


def store_catalog(db: Session, payload: dict, raw_path: Path | None = None) -> CatalogSnapshot:
    """Validate and atomically store a payload as a new catalogue snapshot."""
    signature = payload.get("signature") or {}
    records, report = parse_payload(payload)
    if not records:
        raise RuntimeError(
            "catalogue payload produced no valid records; refusing to store an empty catalogue"
        )
    reported = payload.get("count")
    statistics_payload = compute_statistics(records)

    snapshot = CatalogSnapshot(
        status="running",
        source_name=str(signature.get("source") or "NASA/JPL SBDB Query API"),
        source_version=str(signature.get("version") or ""),
        endpoint=SBDB_QUERY_ENDPOINT,
        query_fields=list(QUERY_FIELDS),
        query_params=dict(QUERY_PARAMS),
        raw_path=_stored_path(raw_path),
        checksum=_checksum(records),
        reported_count=int(reported) if reported is not None else None,
        object_count=len(records),
        rejected_count=report["rejected_rows"],
        duplicate_count=report["rejection_reasons"].get("duplicate_spkid", 0),
        statistics=statistics_payload,
        rejection_log=report,
    )
    db.add(snapshot)
    db.flush()

    rows = [{**record, "catalog_id": snapshot.id} for record in records]
    for start in range(0, len(rows), 2000):
        db.bulk_insert_mappings(NeoObject, rows[start:start + 2000])

    snapshot.status = "complete"
    snapshot.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def ingest_from_file(db: Session, path: Path) -> CatalogSnapshot:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return store_catalog(db, payload, raw_path=path)


def ingest_live(db: Session) -> CatalogSnapshot:
    """Fetch a fresh catalogue from JPL, archive the raw payload, then store it."""
    payload = fetch_catalog_payload()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_path = CATALOG_DIR / f"sbdb_neo_{stamp}.json"
    raw_path.write_text(json.dumps(payload), encoding="utf-8")
    return store_catalog(db, payload, raw_path=raw_path)


# --------------------------------------------------------------------------- #
# Queries
# --------------------------------------------------------------------------- #
def latest_catalog(db: Session) -> CatalogSnapshot | None:
    return (
        db.query(CatalogSnapshot)
        .filter(CatalogSnapshot.status == "complete")
        .order_by(CatalogSnapshot.id.desc())
        .first()
    )


def catalog_meta(snapshot: CatalogSnapshot) -> dict:
    return {
        "uid": snapshot.uid,
        "status": snapshot.status,
        "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
        "completed_at": snapshot.completed_at.isoformat() if snapshot.completed_at else None,
        "source": snapshot.source_name,
        "source_version": snapshot.source_version,
        "endpoint": snapshot.endpoint,
        "query_fields": snapshot.query_fields,
        "query_params": snapshot.query_params,
        "reported_count": snapshot.reported_count,
        "object_count": snapshot.object_count,
        "rejected_count": snapshot.rejected_count,
        "duplicate_count": snapshot.duplicate_count,
        "checksum": snapshot.checksum,
        "raw_path": snapshot.raw_path,
        "error": snapshot.error,
    }


def refresh_state() -> dict:
    return dict(_refresh_state)


def start_refresh(db_factory) -> dict:
    """Start an ingestion in a background thread; returns the current state.

    A second call while one is running is refused, so two ingests cannot race
    and interleave rows into the same catalogue.
    """
    if _refresh_state["running"]:
        return {"started": False, **refresh_state()}
    if not _refresh_lock.acquire(blocking=False):
        return {"started": False, **refresh_state()}

    _refresh_state.update({"running": True, "error": None, "uid": None,
                           "started_at": datetime.now(timezone.utc).isoformat(),
                           "finished_at": None})

    def worker() -> None:
        db = db_factory()
        try:
            snapshot = ingest_live(db)
            _refresh_state["uid"] = snapshot.uid
        except Exception as exc:  # noqa: BLE001 - recorded, never hidden
            _refresh_state["error"] = f"{type(exc).__name__}: {exc}"
            try:
                db.rollback()
            except Exception:  # noqa: BLE001
                pass
        finally:
            _refresh_state.update({"running": False,
                                   "finished_at": datetime.now(timezone.utc).isoformat()})
            db.close()
            _refresh_lock.release()

    threading.Thread(target=worker, name="catalog-refresh", daemon=True).start()
    return {"started": True, **refresh_state()}


SORT_FIELDS = {
    "pdes": NeoObject.pdes,
    "spkid": NeoObject.spkid,
    "a_au": NeoObject.a_au,
    "e": NeoObject.e,
    "i_deg": NeoObject.i_deg,
    "q_au": NeoObject.q_au,
    "ad_au": NeoObject.ad_au,
    "period_years": NeoObject.period_years,
    "diameter_km": NeoObject.diameter_km,
    "h_mag": NeoObject.h_mag,
    "epoch_jd": NeoObject.epoch_jd,
}


def object_row(record: NeoObject) -> dict:
    return {
        "spkid": record.spkid,
        "pdes": record.pdes,
        "name": record.name,
        "full_name": record.full_name,
        "orbit_class": record.orbit_class,
        "orbit_group": record.orbit_group,
        "class_mismatch": record.class_mismatch,
        "pha": record.pha,
        "a_au": record.a_au,
        "e": record.e,
        "i_deg": record.i_deg,
        "om_deg": record.om_deg,
        "w_deg": record.w_deg,
        "ma_deg": record.ma_deg,
        "q_au": record.q_au,
        "ad_au": record.ad_au,
        "period_days": record.period_days,
        "period_years": record.period_years,
        "epoch_jd": record.epoch_jd,
        "h_mag": record.h_mag,
        "diameter_km": record.diameter_km,
        "diameter_source": record.diameter_source,
        "albedo": record.albedo,
        "condition_code": record.condition_code,
        "missing_fields": record.missing_fields or [],
        "data_source": record.data_source,
    }


def object_detail(record: NeoObject, snapshot: CatalogSnapshot) -> dict:
    """Full profile: published elements plus explicitly separated derived values."""
    published = {
        "spkid": record.spkid,
        "designation": record.pdes,
        "name": record.name,
        "full_name": record.full_name,
        "orbit_class_code": record.orbit_class,
        "pha": record.pha,
        "absolute_magnitude_h": record.h_mag,
        "diameter_km": record.diameter_km,
        "albedo": record.albedo,
        "condition_code": record.condition_code,
        "epoch_jd": record.epoch_jd,
        "a_au": record.a_au,
        "e": record.e,
        "i_deg": record.i_deg,
        "om_deg": record.om_deg,
        "w_deg": record.w_deg,
        "ma_deg": record.ma_deg,
        "q_au": record.q_au,
        "ad_au": record.ad_au,
        "period_days": record.period_days,
    }
    derived = {
        "orbit_group": record.orbit_group,
        "period_years": record.period_years,
        "class_mismatch": record.class_mismatch,
        "perihelion_km": round(record.q_au * AU_KM) if record.q_au is not None else None,
        "aphelion_km": round(record.ad_au * AU_KM) if record.ad_au is not None else None,
        "mean_orbital_speed_km_s": (
            round(2 * math.pi * record.a_au * AU_KM / (record.period_days * DAY_S), 4)
            if record.a_au and record.period_days else None
        ),
    }
    return {
        "object": object_row(record),
        "published": published,
        "derived": derived,
        "provenance": {
            "source": record.data_source,
            "catalog_uid": snapshot.uid,
            "retrieved_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
            "endpoint": snapshot.endpoint,
            "query_fields": snapshot.query_fields,
            "checksum": snapshot.checksum,
        },
        "notes": [
            "Osculating orbital elements at the epoch reported by JPL; they change with epoch.",
            "The orbital group is derived from a, q and Q and compared with the published class.",
            "Mean orbital speed is a circular-orbit approximation, 2*pi*a/P, not an instantaneous velocity.",
            "A near-Earth designation is not an impact prediction. See JPL CNEOS for impact monitoring.",
        ],
    }


def _filtered_query(db: Session, snapshot: CatalogSnapshot, *,
                    search: str | None = None,
                  group: str | None = None,
                  min_diameter: float | None = None, max_diameter: float | None = None,
                  min_h: float | None = None, max_h: float | None = None,
                  min_inclination: float | None = None, max_inclination: float | None = None,
                  min_eccentricity: float | None = None, max_eccentricity: float | None = None,
                  min_a: float | None = None, max_a: float | None = None,
                  pha_only: bool = False,
                  has_diameter: bool | None = None,
                  class_mismatch: bool | None = None,
                  sort: str = "a_au", order: str = "asc"):
    """Build the filtered, sorted query (no pagination)."""
    query = db.query(NeoObject).filter(NeoObject.catalog_id == snapshot.id)

    if search:
        term = search.strip()
        like = f"%{term}%"
        # Numeric search matches the numeric designation or the SPK-ID exactly,
        # so "433" finds (433) Eros without scanning every name.
        filters = [
            NeoObject.pdes.ilike(like),
            NeoObject.full_name.ilike(like),
            NeoObject.spkid == term,
        ]
        if term.isdigit():
            filters.append(NeoObject.pdes == term)
        query = query.filter(or_(*filters))

    if group and group != "all":
        query = query.filter(NeoObject.orbit_group == group)
    if pha_only:
        query = query.filter(NeoObject.pha.is_(True))
    if class_mismatch is True:
        query = query.filter(NeoObject.class_mismatch.is_(True))
    elif class_mismatch is False:
        query = query.filter(NeoObject.class_mismatch.is_(False))
    if has_diameter is True:
        query = query.filter(NeoObject.diameter_km.isnot(None))
    if has_diameter is False:
        query = query.filter(NeoObject.diameter_km.is_(None))
    for column, low, high in (
        (NeoObject.diameter_km, min_diameter, max_diameter),
        (NeoObject.h_mag, min_h, max_h),
        (NeoObject.i_deg, min_inclination, max_inclination),
        (NeoObject.e, min_eccentricity, max_eccentricity),
        (NeoObject.a_au, min_a, max_a),
    ):
        if low is not None:
            query = query.filter(column >= low)
        if high is not None:
            query = query.filter(column <= high)

    column = SORT_FIELDS.get(sort)
    if column is None:
        raise ValueError(f"sort must be one of {sorted(SORT_FIELDS)}")
    # NULLs last regardless of direction: an unknown value is not "the smallest".
    direction = column.asc() if order == "asc" else column.desc()
    if search:
        term = search.strip()
        # Exact designations and names outrank substring matches, so a search for
        # "Eros" puts (433) Eros before Anteros or a passing mention.
        relevance = case(
            (NeoObject.pdes == term, 0),
            (NeoObject.spkid == term, 0),
            (NeoObject.name == term, 0),
            (NeoObject.pdes.ilike(f"{term}%"), 1),
            (NeoObject.name.ilike(f"{term}%"), 1),
            else_=2,
        )
        return query.order_by(relevance, column.is_(None), direction, NeoObject.spkid)
    return query.order_by(column.is_(None), direction, NeoObject.spkid)


def query_objects(db: Session, snapshot: CatalogSnapshot, **filters) -> dict:
    """Server-side filter, sort and paginate the catalogue."""
    page = int(filters.pop("page", 1))
    page_size = int(filters.pop("page_size", 50))
    sort = filters.pop("sort", "a_au")
    order = filters.pop("order", "asc")
    query = _filtered_query(db, snapshot, sort=sort, order=order, **filters)
    total = query.count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()

    return {
        "catalog": catalog_meta(snapshot),
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
        "sort": sort,
        "order": order,
        "objects": [object_row(row) for row in rows],
    }


def iter_filtered(db: Session, snapshot: CatalogSnapshot, **filters) -> Iterable[NeoObject]:
    """Yield every matching object in chunks, for CSV export."""
    filters.pop("page", None)
    filters.pop("page_size", None)
    query = _filtered_query(db, snapshot, **filters)
    yield from query.yield_per(1000)


def status_payload(db: Session) -> dict:
    snapshot = latest_catalog(db)
    total_snapshots = db.query(func.count(CatalogSnapshot.id)).scalar() or 0
    if snapshot is None:
        return {
            "has_catalog": False,
            "catalog": None,
            "snapshots": total_snapshots,
            "refresh": refresh_state(),
            "message": (
                "No near-Earth object catalogue has been ingested yet. The catalogue is "
                "separate from the NHATS mission-target research population."
            ),
        }
    return {
        "has_catalog": True,
        "catalog": catalog_meta(snapshot),
        "statistics": snapshot.statistics,
        "snapshots": total_snapshots,
        "refresh": refresh_state(),
        "domains": {
            "catalogue": "SBDB near-Earth objects (this dataset), used for exploration",
            "research": "NHATS mission-target population, used for scoring and experiments",
            "merged": False,
        },
    }
