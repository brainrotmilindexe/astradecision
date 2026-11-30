"""Earth-fixed close-approach sub-points from JPL Horizons.

For each close approach we ask Horizons for the geocentric astrometric RA/Dec of
the object at the encounter epoch, rotate that direction by Greenwich Mean
Sidereal Time, and intersect it with Earth's surface. The result is therefore a
*derived geocentric sub-point*, not a terrain impact point and not the object's
orbital position around the Sun.

Horizons is queried one object at a time, so resolution runs in a small
background pool after the NeoWs feed is returned. Every result (including a
failure) is cached; an object that cannot be resolved keeps the frontend's
illustrative directional fallback and says so explicitly.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import DATA_DIR
from app.core.logging import get_logger
from app.services.http_client import ApiError, fetch_json

logger = get_logger(__name__)

HORIZONS_API = "https://ssd.jpl.nasa.gov/api/horizons.api"
HORIZONS_DOCS = "https://ssd-api.jpl.nasa.gov/doc/horizons.html"
CACHE_DIR = DATA_DIR / "cache" / "horizons"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

SUCCESS_TTL_SECONDS = 90 * 24 * 60 * 60
FAILURE_TTL_SECONDS = 60 * 60
REQUEST_TIMEOUT_SECONDS = 20.0
MAX_WORKERS = 3

SOURCE = {
    "name": "JPL Horizons System",
    "endpoint": HORIZONS_API,
    "documentation": HORIZONS_DOCS,
    "center": "500@399 (geocentric)",
    "method": (
        "Geocentric astrometric RA/Dec at the close-approach epoch, rotated by "
        "Greenwich Mean Sidereal Time to an Earth-fixed sub-point."
    ),
    "accuracy_note": (
        "Derived geocentric sub-point, accurate to well under a degree for "
        "display. Light-time, polar motion and Earth's oblateness are not "
        "modelled; this is not a predicted impact location."
    ),
}

_EXECUTOR = ThreadPoolExecutor(max_workers=MAX_WORKERS, thread_name_prefix="horizons")
_INFLIGHT: set[str] = set()
_INFLIGHT_LOCK = threading.Lock()


def _cache_path(key: str) -> Path:
    return CACHE_DIR / f"{key}.json"


def _cache_key(target: str, epoch_ms: int) -> str:
    # Version the key so resolver changes do not keep serving old results.
    digest = hashlib.sha256(f"v3|{target}|{epoch_ms}".encode("utf-8")).hexdigest()
    return digest[:24]


def _read_cache(key: str) -> dict | None:
    path = _cache_path(key)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _write_cache(key: str, payload: dict) -> dict:
    record = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "fetched_epoch": time.time(),
        "payload": payload,
    }
    path = _cache_path(key)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=1), encoding="utf-8")
    try:
        tmp.chmod(0o600)
    except OSError:  # pragma: no cover - filesystem dependent
        pass
    tmp.replace(path)
    return record


def _fresh(record: dict | None) -> bool:
    if not record:
        return False
    age = time.time() - float(record.get("fetched_epoch", 0))
    status = (record.get("payload") or {}).get("status")
    ttl = SUCCESS_TTL_SECONDS if status == "resolved" else FAILURE_TTL_SECONDS
    return age <= ttl


def target_query(designation: str) -> str | None:
    """Return a safe Horizons designation (without the ``DES=`` wrapper)."""
    clean = (designation or "").strip().strip("()").strip()
    if not clean or len(clean) > 40:
        return None
    if any(token in clean for token in (";", "'", '"', "\n", "\r")):
        return None
    # Provisional designation, e.g. 2016 CE30, 2009 EO2, 1998 KY26. Check this
    # before treating the leading year as a permanent number.
    if re.match(r"^\d{4} [A-Z]{1,2}\d{0,3}[A-Z]?$", clean):
        return clean
    numbered = re.match(r"^(\d{1,7})\b", clean)
    if numbered:
        return numbered.group(1)
    return None


def _julian_date(when: datetime) -> float:
    """Julian Date from a UTC datetime (Fliegel–Van Flandern style)."""
    year, month = when.year, when.month
    day = when.day
    if month <= 2:
        year -= 1
        month += 12
    a = year // 100
    b = 2 - a + a // 4
    fraction = (
        (when.hour + when.minute / 60 + (when.second + when.microsecond / 1e6) / 3600) / 24
    )
    return (
        math.floor(365.25 * (year + 4716))
        + math.floor(30.6001 * (month + 1))
        + day
        + b
        - 1524.5
        + fraction
    )


def gmst_deg(when: datetime) -> float:
    """Greenwich Mean Sidereal Time in degrees (IAU 1982 expression)."""
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    when = when.astimezone(timezone.utc)
    jd = _julian_date(when)
    t = (jd - 2451545.0) / 36525.0
    theta = (
        280.46061837
        + 360.98564736629 * (jd - 2451545.0)
        + 0.000387933 * t * t
        - (t * t * t) / 38710000.0
    )
    return theta % 360.0


def subpoint_from_radec(ra_deg: float, dec_deg: float, when: datetime) -> tuple[float, float]:
    """Earth-fixed (geocentric latitude, east longitude) for a sky direction."""
    theta = gmst_deg(when)
    lon = ((ra_deg - theta + 180.0) % 360.0) - 180.0
    return dec_deg, lon


def _lat_text(value: float) -> str:
    return f"{abs(value):.2f}°{'N' if value >= 0 else 'S'}"


def _lon_text(value: float) -> str:
    return f"{abs(value):.2f}°{'E' if value >= 0 else 'W'}"


def _parse_ephemeris(text: str) -> tuple[float, float, str | None] | None:
    if "$$SOE" not in text or "$$EOE" not in text:
        return None
    block = text.split("$$SOE", 1)[1].split("$$EOE", 1)[0]
    rows = []
    for line in block.splitlines():
        line = line.strip()
        if not line:
            continue
        numbers = re.findall(r"-?\d+\.\d+", line)
        if len(numbers) < 2:
            continue
        try:
            rows.append((float(numbers[-2]), float(numbers[-1])))
        except ValueError:  # pragma: no cover - regex guarantees floats
            continue
    if not rows:
        return None
    ra, dec = rows[len(rows) // 2]
    if not (-90.0 <= dec <= 90.0) or not (0.0 <= ra < 360.0):
        return None
    match = re.search(r"Target body name:\s*(.+?)\s*\{source:", text)
    name = match.group(1).strip() if match else None
    return ra, dec, name


def _fetch_horizons(target: str, epoch_ms: int):
    when = datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc)
    # Centre the one-minute sampling on the exact encounter epoch; the parser
    # selects the middle row.
    start_dt = datetime.fromtimestamp((epoch_ms - 60_000) / 1000, tz=timezone.utc)
    stop_dt = datetime.fromtimestamp((epoch_ms + 60_000) / 1000, tz=timezone.utc)
    start = start_dt.strftime("%Y-%m-%d %H:%M")
    stop = stop_dt.strftime("%Y-%m-%d %H:%M")
    # Horizons resolves a permanent number as "504680;", but a provisional
    # designation needs the DES= prefix ("DES=2009 EO2;").
    command = f"'{target};'" if target.isdigit() else f"'DES={target};'"
    return fetch_json(
        HORIZONS_API,
        {
            "format": "json",
            "COMMAND": command,
            "OBJ_DATA": "'NO'",
            "MAKE_EPHEM": "'YES'",
            "EPHEM_TYPE": "'OBSERVER'",
            "CENTER": "'500@399'",
            "START_TIME": f"'{start}'",
            "STOP_TIME": f"'{stop}'",
            "STEP_SIZE": "'1 m'",
            "QUANTITIES": "'1'",
            "ANG_FORMAT": "'DEG'",
            "CSV_FORMAT": "'YES'",
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
        max_retries=1,
    )


def fetch_subpoint(designation: str, epoch_ms: int, *, use_cache: bool = True) -> dict:
    """Resolve (or return a cached) Earth-fixed sub-point for one encounter."""
    target = target_query(designation)
    if target is None:
        return {
            "status": "unavailable",
            "reason": "designation cannot be mapped to a JPL Horizons target",
            "source": SOURCE["name"],
        }
    key = _cache_key(target, epoch_ms)
    record = _read_cache(key) if use_cache else None
    if _fresh(record):
        cached = dict(record["payload"])
        cached["cached"] = True
        return cached

    try:
        result = _fetch_horizons(target, epoch_ms)
        text = str((result.payload or {}).get("result") or "")
        parsed = _parse_ephemeris(text)
        if parsed is None:
            raise ValueError("Horizons returned no usable RA/Dec for this object")
        ra, dec, resolved_name = parsed
        when = datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc)
        lat, lon = subpoint_from_radec(ra, dec, when)
        payload = {
            "status": "resolved",
            "lat_deg": round(lat, 5),
            "lon_deg": round(lon, 5),
            "lat_text": _lat_text(lat),
            "lon_text": _lon_text(lon),
            "ra_deg": round(ra, 6),
            "dec_deg": round(dec, 6),
            "gmst_deg": round(gmst_deg(when), 5),
            "epoch_utc": when.isoformat(),
            "method": "horizons_geocentric_astrometric_radec",
            "derived": True,
            "resolved_target": resolved_name,
            "retrieved_at": result.retrieved_at,
            "source": SOURCE["name"],
            "source_url": HORIZONS_API,
            "accuracy_note": SOURCE["accuracy_note"],
            "cached": False,
        }
        _write_cache(key, payload)
        return payload
    except (ApiError, ValueError, TypeError, OSError) as exc:
        payload = {
            "status": "unavailable",
            "reason": str(exc)[:240],
            "source": SOURCE["name"],
            "source_url": HORIZONS_API,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "cached": False,
        }
        _write_cache(key, payload)
        logger.warning("Horizons sub-point unavailable for %s: %s", designation, exc)
        return payload


def cached_subpoint(designation: str, epoch_ms: int) -> dict:
    """Return a fresh cached position, or a pending placeholder (never network)."""
    target = target_query(designation)
    if target is None:
        return {
            "status": "unavailable",
            "reason": "designation cannot be mapped to a JPL Horizons target",
            "source": SOURCE["name"],
        }
    record = _read_cache(_cache_key(target, epoch_ms))
    if _fresh(record):
        cached = dict(record["payload"])
        cached["cached"] = True
        return cached
    return {
        "status": "pending",
        "reason": "Earth-fixed sub-point is being resolved with JPL Horizons",
        "source": SOURCE["name"],
    }


def attach_positions(approaches: list[dict]) -> list[dict]:
    """Attach cached positions to approaches without blocking on Horizons."""
    for approach in approaches:
        approach["position"] = cached_subpoint(approach["des"], approach["epoch_ms"])
    return approaches


def position_summary(approaches: list[dict]) -> dict:
    counts = {"resolved": 0, "pending": 0, "unavailable": 0}
    for approach in approaches:
        status = (approach.get("position") or {}).get("status", "pending")
        counts[status if status in counts else "unavailable"] += 1
    return {"total": len(approaches), **counts, "source": SOURCE["name"]}


def _resolve(designation: str, epoch_ms: int, key: str) -> None:
    try:
        fetch_subpoint(designation, epoch_ms)
    finally:
        with _INFLIGHT_LOCK:
            _INFLIGHT.discard(key)


def queue_missing(approaches: list[dict]) -> int:
    """Queue background Horizons lookups for approaches without a fresh result."""
    queued = 0
    for approach in approaches:
        status = (approach.get("position") or {}).get("status")
        if status in {"resolved", "unavailable"}:
            continue
        target = target_query(approach["des"])
        if target is None:
            continue
        key = _cache_key(target, approach["epoch_ms"])
        with _INFLIGHT_LOCK:
            if key in _INFLIGHT:
                continue
            _INFLIGHT.add(key)
        try:
            _EXECUTOR.submit(_resolve, approach["des"], approach["epoch_ms"], key)
            queued += 1
        except RuntimeError:  # executor already shut down
            with _INFLIGHT_LOCK:
                _INFLIGHT.discard(key)
            break
    return queued


def shutdown(wait: bool = False) -> None:
    _EXECUTOR.shutdown(wait=wait, cancel_futures=True)
