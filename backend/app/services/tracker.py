"""Near-Earth Object encounter tracking from NASA's NeoWs API.

Design constraints:

* Every number shown is returned by NASA NeoWs and stored with the request that
  produced it. Feed requests are cached per seven-day window because NeoWs
  enforces both a seven-day maximum window and a public rate limit.
* Multi-window requests are assembled from independently cached windows. If a
  window fails, the response says so and never fills the gap with estimates.
* NeoWs supplies encounter distances and relative velocities, not osculating
  state vectors. Earth-fixed directions are resolved separately from JPL
  Horizons and attached when available; approaches without a resolved
  sub-point keep a clearly labelled illustrative direction, never a fabricated
  orbital position.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from app.core.config import DATA_DIR, NASA_API_KEY
from app.core.logging import get_logger
from app.services import horizons
from app.services.http_client import ApiError, FetchResult, fetch_json

logger = get_logger(__name__)

NEO_API_BASE = "https://api.nasa.gov/neo/rest/v1"
NEO_FEED_ENDPOINT = f"{NEO_API_BASE}/feed"
NEO_OBJECT_ENDPOINT = f"{NEO_API_BASE}/neo"

CACHE_DIR = DATA_DIR / "cache" / "neows"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

FEED_TTL_SECONDS = float(6 * 60 * 60)
DETAIL_TTL_SECONDS = float(24 * 60 * 60)
MAX_RANGE_DAYS = 31
MAX_WINDOW_DAYS = 7

DISCLAIMER = (
    "A Potentially Hazardous Asteroid (PHA) classification is defined by orbit size and a "
    "minimum close-approach distance. It does not indicate that an object will collide with "
    "Earth, and this tracker publishes no impact probability. Distances and velocities are "
    "NASA NeoWs close-approach measurements."
)

POSITION_NOTE = (
    "NeoWs publishes encounter distance and relative velocity, not an osculating state vector. "
    "Where JPL Horizons resolves the object, the 3D marker sits above a derived Earth-fixed "
    "sub-point (geocentric RA/Dec rotated by GMST); otherwise its direction is explicitly "
    "labelled illustrative. Radial distance is the measured close-approach distance (log-scaled "
    "by default), and marker size is illustrative. Neither is an orbital position."
)


class TrackerError(RuntimeError):
    """User-facing tracker failure with an actionable message."""


def _iso_date(value: str, label: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{label} must be an ISO date (YYYY-MM-DD)") from exc
    if parsed < date(2015, 1, 1):
        raise ValueError(f"{label} must be on or after 2015-01-01 (NeoWs coverage)")
    return parsed


def _windows(start: date, end: date) -> list[tuple[date, date]]:
    windows = []
    cursor = start
    while cursor <= end:
        window_end = min(cursor + timedelta(days=MAX_WINDOW_DAYS - 1), end)
        windows.append((cursor, window_end))
        cursor = window_end + timedelta(days=1)
    return windows


def _cache_path(kind: str, key: str) -> Path:
    return CACHE_DIR / f"{kind}_{key}.json"


def _read_cache(kind: str, key: str) -> dict | None:
    path = _cache_path(kind, key)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _write_cache(kind: str, key: str, payload: dict, meta: dict) -> dict:
    record = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "fetched_epoch": time.time(),
        "checksum_sha256": hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest(),
        "meta": meta,
        "payload": payload,
    }
    path = _cache_path(kind, key)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(record, indent=1), encoding="utf-8")
    temporary.replace(path)
    return record


def _age_seconds(record: dict) -> float:
    return time.time() - float(record.get("fetched_epoch", 0))


def _sanitize_meta(result) -> dict:
    meta = result.meta()
    meta["params"] = {k: v for k, v in meta.get("params", {}).items() if k != "api_key"}
    meta["api_key_redacted"] = True
    return meta


def _redact_url(url: str) -> str:
    return re.sub(r"api_key=[^&]+", "api_key=REDACTED", url)


def _fetch_feed_window(start: date, end: date) -> FetchResult:
    """Fetch one <=7-day NeoWs window. Kept separate for testability."""
    return fetch_json(
        NEO_FEED_ENDPOINT,
        {
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "api_key": NASA_API_KEY,
        },
        max_retries=2,
    )


def _float(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _diameter(neo: dict) -> tuple[float | None, float | None]:
    diameter = neo.get("estimated_diameter") or {}
    km = diameter.get("kilometers") or {}
    return _float(km.get("estimated_diameter_min")), _float(km.get("estimated_diameter_max"))


def _display_designation(name: str) -> str:
    text = (name or "").strip()
    # "(2016 CE30)" -> "2016 CE30", but keep "504680 (2009 EO2)" intact.
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1]
    return text.strip()


def _normalize_approach(neo: dict, approach: dict) -> dict | None:
    epoch_ms = _float(approach.get("epoch_date_close_approach"))
    velocity = _float((approach.get("relative_velocity") or {}).get("kilometers_per_second"))
    miss = approach.get("miss_distance") or {}
    miss_au = _float(miss.get("astronomical"))
    miss_km = _float(miss.get("kilometers"))
    miss_lunar = _float(miss.get("lunar"))
    close_date = approach.get("close_approach_date")
    close_full = approach.get("close_approach_date_full")
    if epoch_ms is None or velocity is None or miss_au is None or not close_date:
        return None
    if epoch_ms <= 0 or velocity < 0 or miss_au < 0:
        return None
    diameter_min, diameter_max = _diameter(neo)
    name = str(neo.get("name") or "").strip()
    if not name:
        return None
    missing = []
    if diameter_min is None or diameter_max is None:
        missing.append("diameter")
    if _float(neo.get("absolute_magnitude_h")) is None:
        missing.append("absolute_magnitude_h")
    if not neo.get("nasa_jpl_url"):
        missing.append("jpl_url")
    mean = (diameter_min + diameter_max) / 2 if diameter_min is not None and diameter_max is not None else None
    return {
        "id": f"{neo.get('id')}:{int(epoch_ms)}",
        "neo_id": str(neo.get("id") or ""),
        "neo_reference_id": str(neo.get("neo_reference_id") or ""),
        "name": name,
        "des": _display_designation(name),
        "is_pha": bool(neo.get("is_potentially_hazardous_asteroid")),
        "is_sentry": bool(neo.get("is_sentry_object")),
        "absolute_magnitude_h": _float(neo.get("absolute_magnitude_h")),
        "diameter_min_km": diameter_min,
        "diameter_max_km": diameter_max,
        "diameter_mean_km": mean,
        "velocity_km_s": velocity,
        "velocity_km_h": _float((approach.get("relative_velocity") or {}).get("kilometers_per_hour")),
        "miss_distance_au": miss_au,
        "miss_distance_km": miss_km,
        "miss_distance_lunar": miss_lunar,
        "close_approach_date": close_date,
        "close_approach_datetime": close_full,
        "epoch_ms": int(epoch_ms),
        "orbiting_body": approach.get("orbiting_body") or "Earth",
        "jpl_url": neo.get("nasa_jpl_url"),
        "data_quality": {
            "diameter": "estimated_range" if mean is not None else "missing",
            "distance": "reported",
            "velocity": "reported",
            "position": "not_published",
        },
        "missing_fields": missing,
        "distance_km_derived": miss_au * 149_597_870.7,
    }


def _window_key(start: date, end: date) -> str:
    return f"{start.isoformat()}_{end.isoformat()}"


def fetch_feed(start_date: str | None = None, end_date: str | None = None,
               refresh: bool = False) -> dict:
    today = datetime.now(timezone.utc).date()
    start = _iso_date(start_date, "start_date") if start_date else today
    end = _iso_date(end_date, "end_date") if end_date else start + timedelta(days=6)
    if end < start:
        raise ValueError("end_date must be on or after start_date")
    span = (end - start).days + 1
    if span > MAX_RANGE_DAYS:
        raise ValueError(f"date range is limited to {MAX_RANGE_DAYS} days per request")

    approaches: list[dict] = []
    requests_meta: list[dict] = []
    warnings: list[str] = []
    rejected = 0
    rejection_reasons: list[str] = []
    cached_flags: list[bool] = []
    stale_any = False
    last_updated: str | None = None
    raw_element_count = 0
    raw_approach_count = 0
    non_earth_approaches = 0
    raw_objects: set[str] = set()
    element_count_checked = 0
    element_count_mismatches: list[dict] = []

    for window_start, window_end in _windows(start, end):
        key = _window_key(window_start, window_end)
        record = _read_cache("feed", key)
        state = "hit" if record and _age_seconds(record) <= FEED_TTL_SECONDS and not refresh else "miss"
        meta: dict = {}
        payload: dict | None = None
        window_warning = None

        if state == "hit":
            payload = record["payload"]
            meta = record.get("meta", {})
            cached_flags.append(True)
            last_updated = max(last_updated or "", record.get("fetched_at", "")) or None
        else:
            try:
                result = _fetch_feed_window(window_start, window_end)
                payload = result.payload
                meta = _sanitize_meta(result)
                record = _write_cache("feed", key, payload, meta)
                cached_flags.append(False)
                state = "fresh"
                last_updated = max(last_updated or "", record["fetched_at"]) or None
            except ApiError as exc:
                if record:
                    payload = record["payload"]
                    meta = record.get("meta", {})
                    state = "stale"
                    stale_any = True
                    cached_flags.append(True)
                    last_updated = max(last_updated or "", record.get("fetched_at", "")) or None
                    window_warning = (
                        f"Live refresh for {window_start}–{window_end} failed ({exc}); "
                        "the last verified cached window is shown and marked stale."
                    )
                else:
                    window_warning = f"Window {window_start}–{window_end} could not be retrieved: {exc}"
                    warnings.append(window_warning)
                    requests_meta.append({
                        "start_date": window_start.isoformat(),
                        "end_date": window_end.isoformat(),
                        "status": "failed",
                        "ok": False,
                        "error": str(exc),
                        "cached": False,
                        "stale": False,
                    })
                    continue
        if window_warning:
            warnings.append(window_warning)

        requests_meta.append({
            "start_date": window_start.isoformat(),
            "end_date": window_end.isoformat(),
            "status": "cached" if state == "hit" else state,
            "ok": True,
            "cached": state in {"hit", "cached", "stale"},
            "stale": state == "stale",
            "retrieved_at": meta.get("retrieved_at") or (record or {}).get("fetched_at"),
            "checksum_sha256": meta.get("checksum_sha256") or (record or {}).get("checksum_sha256"),
            "attempts": meta.get("attempts"),
            "elapsed_ms": meta.get("elapsed_ms"),
            "endpoint": _redact_url(meta.get("url") or NEO_FEED_ENDPOINT),
        })

        raw_element_count += int((payload or {}).get("element_count") or 0)
        objects = (payload or {}).get("near_earth_objects") or {}
        if not isinstance(objects, dict):
            warnings.append(f"Window {window_start}–{window_end} returned an unexpected payload shape.")
            continue
        window_objects: set[str] = set()
        for day, neos in objects.items():
            if not isinstance(neos, list):
                continue
            for neo in neos:
                object_key = str(neo.get("id") or neo.get("name") or "")
                raw_objects.add(object_key)
                window_objects.add(object_key)
                for approach in (neo.get("close_approach_data") or []):
                    raw_approach_count += 1
                    if (approach.get("orbiting_body") or "Earth") != "Earth":
                        non_earth_approaches += 1
                        continue
                    normalized = _normalize_approach(neo, approach)
                    if normalized is None:
                        rejected += 1
                        if len(rejection_reasons) < 10:
                            rejection_reasons.append(
                                f"{neo.get('name') or neo.get('id') or 'unknown object'} on {day}: "
                                "missing or invalid close-approach field"
                            )
                        continue
                    approaches.append(normalized)

        declared = int((payload or {}).get("element_count") or 0)
        element_count_checked += 1
        if len(window_objects) != declared:
            element_count_mismatches.append({
                "start_date": window_start.isoformat(),
                "end_date": window_end.isoformat(),
                "reported": declared,
                "returned_unique_objects": len(window_objects),
            })

    for mismatch in element_count_mismatches:
        warnings.append(
            f"NeoWs element_count mismatch for {mismatch['start_date']}–{mismatch['end_date']}: "
            f"reported {mismatch['reported']} objects but returned "
            f"{mismatch['returned_unique_objects']} unique objects."
        )

    failed_windows = [r for r in requests_meta if not r.get("ok")]
    stale_windows = [r for r in requests_meta if r.get("status") == "stale"]
    fresh_windows = [r for r in requests_meta if r.get("status") == "fresh"]
    cached_windows = [r for r in requests_meta if r.get("status") == "cached"]
    total_windows = len(requests_meta)
    if failed_windows:
        warnings.append(
            f"Coverage: {total_windows - len(failed_windows)} of {total_windows} API windows available; "
            f"missing {', '.join(f'{r["start_date"]}–{r["end_date"]}' for r in failed_windows)}. "
            "No rows were invented for missing windows."
        )
    if stale_windows:
        warnings.append(
            f"Cache fallback: {len(stale_windows)} window(s) could not be refreshed and are shown from "
            "the last verified cached response; their counts may be older than the live NeoWs data."
        )

    if not approaches and warnings:
        rate_limited = any("429" in w or "rate limit" in w.lower() for w in warnings)
        if rate_limited:
            raise TrackerError(
                "NASA NeoWs rate limit reached (HTTP 429). The public DEMO_KEY allows only a small "
                "number of requests per hour, and no cached data was available for this date range. "
                "Wait for the quota window to reset, or set NASA_API_KEY in the backend environment "
                "and restart the API. No observations were generated to fill the gap."
            )
        raise TrackerError(
            "NASA NeoWs did not return usable close-approach data and no cached data was available "
            f"for this date range. First upstream error: {warnings[0]}. Wait and retry, or set "
            "NASA_API_KEY for a higher request limit. No observations were generated to fill the gap."
        )

    unique: dict[str, dict] = {}
    for approach in sorted(approaches, key=lambda a: a["epoch_ms"]):
        existing = unique.get(approach["id"])
        if existing is None or approach["epoch_ms"] < existing["epoch_ms"]:
            unique[approach["id"]] = approach
    duplicates_removed = len(approaches) - len(unique)
    approaches = sorted(unique.values(), key=lambda a: a["epoch_ms"])
    normalized_objects = {a["neo_id"] for a in approaches}
    completeness = {
        "raw_element_count": raw_element_count,
        "element_count_checked": element_count_checked,
        "element_count_mismatches": element_count_mismatches,
        "raw_approaches": raw_approach_count,
        "raw_objects": len(raw_objects),
        "normalised_approaches": len(approaches),
        "normalised_objects": len(normalized_objects),
        "duplicates_removed": duplicates_removed,
        "rejected_records": rejected,
        "non_earth_approaches": non_earth_approaches,
        "objects_without_earth_approach": len(raw_objects - normalized_objects),
        "complete": bool(
            rejected == 0
            and non_earth_approaches == 0
            and len(raw_objects - normalized_objects) == 0
            and not element_count_mismatches
            and not failed_windows
        ),
        "method": (
            "NeoWs element_count and every returned close-approach record are compared with "
            "the normalised rows; gaps are reported, never backfilled."
        ),
    }
    if not completeness["complete"]:
        warnings.append(
            "Completeness check: "
            f"{raw_approach_count} raw approach records, {len(approaches)} normalised, "
            f"{rejected} rejected, {len(raw_objects - normalized_objects)} object(s) without an "
            f"Earth approach, {len(element_count_mismatches)} element_count mismatch(es)."
        )
    approaches = horizons.attach_positions(approaches)

    def _minimum(key: str):
        values = [a[key] for a in approaches if a.get(key) is not None]
        return min(values) if values else None

    def _maximum(key: str):
        values = [a[key] for a in approaches if a.get(key) is not None]
        return max(values) if values else None

    closest = min(approaches, key=lambda a: a["miss_distance_au"], default=None)
    fastest = max(approaches, key=lambda a: a["velocity_km_s"], default=None)
    largest = max((a for a in approaches if a["diameter_mean_km"] is not None),
                  key=lambda a: a["diameter_mean_km"], default=None)
    pha_objects = {a["neo_id"] for a in approaches if a["is_pha"]}
    missing_counts: dict[str, int] = {}
    for approach in approaches:
        for field in approach["missing_fields"]:
            missing_counts[field] = missing_counts.get(field, 0) + 1

    return {
        "kind": "neo_feed",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "last_updated": last_updated,
        "cached": bool(cached_flags) and all(cached_flags) and not failed_windows,
        "stale": stale_any,
        "source": {
            "name": "NASA NeoWs (Near Earth Object Web Service)",
            "endpoint": NEO_FEED_ENDPOINT,
            "documentation": "https://api.nasa.gov/",
            "provider": "NASA/JPL CNEOS data served by api.nasa.gov",
            "api_key_mode": "configured" if NASA_API_KEY != "DEMO_KEY" else "DEMO_KEY",
            "request_note": (
                "Queries are split into windows of at most seven days, the documented NeoWs maximum. "
                "Each window is cached independently with its response checksum."
            ),
            "position_source": horizons.SOURCE,
        },
        "window": {
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "days": span,
            "api_windows": len(requests_meta),
        },
        "coverage": {
            "requested_days": span,
            "api_windows": total_windows,
            "fresh_windows": len(fresh_windows),
            "cached_windows": len(cached_windows),
            "stale_windows": len(stale_windows),
            "failed_windows": len(failed_windows),
            "failed_ranges": [
                {
                    "start_date": r["start_date"],
                    "end_date": r["end_date"],
                    "error": r.get("error"),
                }
                for r in failed_windows
            ],
            "stale_ranges": [
                {
                    "start_date": r["start_date"],
                    "end_date": r["end_date"],
                    "retrieved_at": r.get("retrieved_at"),
                }
                for r in stale_windows
            ],
            "complete": len(failed_windows) == 0,
            "partial": bool(failed_windows) and bool(approaches),
        },
        "counts": {
            "approaches": len(approaches),
            "unique_objects": len({a["neo_id"] for a in approaches}),
            "pha_approaches": sum(1 for a in approaches if a["is_pha"]),
            "pha_objects": len(pha_objects),
            "within_one_lunar_distance": sum(
                1 for a in approaches if (a["miss_distance_lunar"] or 99) < 1
            ),
            "rejected_records": rejected,
        },
        "extremes": {
            "closest": closest,
            "fastest": fastest,
            "largest": largest,
            "min_miss_distance_au": _minimum("miss_distance_au"),
            "max_miss_distance_au": _maximum("miss_distance_au"),
            "max_velocity_km_s": _maximum("velocity_km_s"),
            "max_diameter_km": _maximum("diameter_mean_km"),
        },
        "missing_fields": missing_counts,
        "completeness": completeness,
        "validation": {
            "rejected_records": rejected,
            "reasons": rejection_reasons,
            "rules": [
                "close-approach epoch, relative velocity and miss distance must be present and non-negative",
                "diameter is optional but always flagged when unavailable",
                "duplicate object/epoch approaches are collapsed",
            ],
        },
        "requests": requests_meta,
        "warnings": warnings,
        "approaches": approaches,
        "position_summary": horizons.position_summary(approaches),
        "disclaimer": DISCLAIMER,
        "position_note": POSITION_NOTE,
        "software_version": "tracker-1.0.0",
    }


def _fetch_object(neo_id: str) -> FetchResult:
    return fetch_json(
        f"{NEO_OBJECT_ENDPOINT}/{neo_id}",
        {"api_key": NASA_API_KEY},
        max_retries=2,
    )


def fetch_object(neo_id: str, epoch_ms: int | None = None) -> dict:
    if not re.fullmatch(r"\d{1,20}", neo_id or ""):
        raise ValueError("NeoWs object id must be numeric")
    record = _read_cache("neo", neo_id)
    stale = False
    if record and _age_seconds(record) <= DETAIL_TTL_SECONDS:
        payload = record["payload"]
        meta = record.get("meta", {})
        cached = True
        fetched_at = record.get("fetched_at")
    else:
        try:
            result = _fetch_object(neo_id)
            payload = result.payload
            meta = _sanitize_meta(result)
            record = _write_cache("neo", neo_id, payload, meta)
            cached = False
            fetched_at = record["fetched_at"]
        except ApiError as exc:
            if record:
                payload = record["payload"]
                meta = record.get("meta", {})
                cached = True
                stale = True
                fetched_at = record.get("fetched_at")
            else:
                if exc.status == 404:
                    raise LookupError(f"NASA NeoWs has no object with id {neo_id}") from exc
                if exc.status == 429:
                    raise TrackerError(
                        "NASA NeoWs rate limit reached while loading this object (HTTP 429). "
                        "No cached detail was available. Wait for the quota window to reset, or set "
                        "NASA_API_KEY in the backend environment and restart the API."
                    ) from exc
                raise TrackerError(f"NASA NeoWs object lookup failed: {exc}") from exc

    if str(payload.get("id")) != neo_id:
        raise TrackerError("NeoWs returned an object with an unexpected identifier")

    diameter_min, diameter_max = _diameter(payload)
    orbital = payload.get("orbital_data") or {}
    elements = {
        "orbit_id": orbital.get("orbit_id"),
        "orbit_determination_date": orbital.get("orbit_determination_date"),
        "first_observation_date": orbital.get("first_observation_date"),
        "last_observation_date": orbital.get("last_observation_date"),
        "data_arc_in_days": _float(orbital.get("data_arc_in_days")),
        "observations_used": _float(orbital.get("observations_used")),
        "orbit_uncertainty": _float(orbital.get("orbit_uncertainty")),
        "minimum_orbit_intersection_au": _float(orbital.get("minimum_orbit_intersection")),
        "jupiter_tisserand_parameter": _float(orbital.get("jupiter_tisserand_parameter")),
        "epoch_osculation": orbital.get("epoch_osculation"),
        "eccentricity": _float(orbital.get("eccentricity")),
        "semi_major_axis_au": _float(orbital.get("semi_major_axis")),
        "inclination_deg": _float(orbital.get("inclination")),
        "ascending_node_longitude_deg": _float(orbital.get("ascending_node_longitude")),
        "orbital_period_days": _float(orbital.get("orbital_period")),
        "perihelion_distance_au": _float(orbital.get("perihelion_distance")),
        "aphelion_distance_au": _float(orbital.get("aphelion_distance")),
        "mean_anomaly_deg": _float(orbital.get("mean_anomaly")),
        "mean_motion_deg_per_day": _float(orbital.get("mean_motion")),
    }
    orbit_class = orbital.get("orbit_class") or {}
    approaches = []
    for raw in (payload.get("close_approach_data") or []):
        if (raw.get("orbiting_body") or "Earth") != "Earth":
            continue
        normalized = _normalize_approach(payload, raw)
        if normalized:
            approaches.append(normalized)
    approaches.sort(key=lambda a: a["epoch_ms"])
    approaches = horizons.attach_positions(approaches)
    if epoch_ms is not None:
        requested = next((a for a in approaches if a["epoch_ms"] == epoch_ms), None)
        if requested is not None:
            requested["position"] = horizons.fetch_subpoint(requested["des"], requested["epoch_ms"])

    return {
        "kind": "neo_detail",
        "neo_id": neo_id,
        "retrieved_at": fetched_at,
        "cached": cached,
        "stale": stale,
        "source": {
            "name": "NASA NeoWs object lookup",
            "endpoint": _redact_url(meta.get("url") or f"{NEO_OBJECT_ENDPOINT}/{neo_id}"),
            "documentation": "https://api.nasa.gov/",
            "api_key_mode": "configured" if NASA_API_KEY != "DEMO_KEY" else "DEMO_KEY",
            "position_source": horizons.SOURCE,
        },
        "object": {
            "id": str(payload.get("id")),
            "name": payload.get("name"),
            "des": _display_designation(str(payload.get("name") or "")),
            "is_pha": bool(payload.get("is_potentially_hazardous_asteroid")),
            "is_sentry": bool(payload.get("is_sentry_object")),
            "absolute_magnitude_h": _float(payload.get("absolute_magnitude_h")),
            "diameter_min_km": diameter_min,
            "diameter_max_km": diameter_max,
            "diameter_mean_km": (diameter_min + diameter_max) / 2
            if diameter_min is not None and diameter_max is not None else None,
            "jpl_url": payload.get("nasa_jpl_url"),
            "orbital_data_available": bool(orbital),
        },
        "orbital_data": {
            "orbit_class_type": orbit_class.get("orbit_class_type"),
            "orbit_class_description": orbit_class.get("orbit_class_description"),
            "orbit_class_range": orbit_class.get("orbit_class_range"),
            "elements": elements,
        },
        "close_approaches": approaches,
        "position_summary": horizons.position_summary(approaches),
        "links": {
            "jpl": payload.get("nasa_jpl_url"),
            "neo_web_service": f"{NEO_OBJECT_ENDPOINT}/{neo_id}",
            "cneos": "https://cneos.jpl.nasa.gov/",
            "sentry": "https://cneos.jpl.nasa.gov/sentry/",
        },
        "data_notes": [
            "Orbital elements are the osculating elements published by NeoWs/JPL for the stated epoch.",
            "Diameter values are NeoWs estimates derived from absolute magnitude and an assumed albedo, not direct measurements.",
            "A PHA classification does not imply an impact on any date.",
            "Close-approach times are UTC; one object may appear multiple times.",
            *(["Live detail refresh failed; this object is shown from the last verified cache."] if stale else []),
        ],
        "disclaimer": DISCLAIMER,
        "software_version": "tracker-1.0.0",
    }
