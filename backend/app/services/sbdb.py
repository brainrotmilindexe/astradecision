"""Client for the NASA/JPL Small-Body Database APIs.

* ``sbdb_query.api`` is used once to retrieve the whole NEO physical-property
  table (fields are explicitly requested; the payload is cached as a raw snapshot).
* ``sbdb.api`` is used for single-object detail when a candidate profile needs
  the full physical-parameter records with references and uncertainties.
"""
from __future__ import annotations

from app.core.config import SBDB_API, SBDB_NEO_FIELDS, SBDB_QUERY_API
from app.services.http_client import FetchResult, fetch_json


def fetch_neo_population(fields: list[str] | None = None) -> FetchResult:
    fields = fields or SBDB_NEO_FIELDS
    result = fetch_json(
        SBDB_QUERY_API,
        {"fields": ",".join(fields), "sb-kind": "a", "sb-group": "neo"},
        timeout=180,
    )
    payload = result.payload
    if "fields" not in payload or "data" not in payload:
        raise ValueError("unexpected SBDB query payload (missing fields/data)")
    if "count" in payload:
        reported = int(payload.get("count") or 0)
        rows = len(payload.get("data") or [])
        if reported != rows:
            raise ValueError(
                f"SBDB response incomplete: reported count {reported} but returned {rows} rows"
            )
    return result


def population_rows(result: FetchResult) -> list[dict]:
    """Zip the columnar SBDB response into row dictionaries."""
    fields = result.payload["fields"]
    rows = result.payload.get("data") or []
    out = []
    for values in rows:
        out.append({fields[i]: values[i] for i in range(min(len(fields), len(values)))})
    return out


def fetch_json_probe() -> FetchResult:
    """Minimal connectivity probe against the SBDB query endpoint."""
    return fetch_json(SBDB_QUERY_API, {"fields": "full_name", "sb-kind": "a", "limit": 1})


def fetch_object(des: str) -> FetchResult:
    return fetch_json(SBDB_API, {"sstr": des, "phys-par": 1, "full-prec": 1})


def physical_parameters(detail: dict) -> dict:
    """Flatten phys_par records, preserving value, sigma, units and reference."""
    out = {}
    for par in detail.get("phys_par") or []:
        name = par.get("name")
        if not name:
            continue
        out[name] = {
            "value": par.get("value"),
            "sigma": par.get("sigma"),
            "units": par.get("units"),
            "title": par.get("title"),
            "reference": par.get("ref"),
            "notes": par.get("notes"),
        }
    orbit = detail.get("orbit") or {}
    return {
        "parameters": out,
        "condition_code": orbit.get("condition_code"),
        "orbit_id": orbit.get("orbit_id"),
        "data_arc": orbit.get("data_arc"),
        "rms": orbit.get("rms"),
        "moid_au": orbit.get("moid"),
        "elements": orbit.get("elements") or [],
        "object": detail.get("object") or {},
    }
