"""Client for the NASA/JPL NHATS API (https://ssd-api.jpl.nasa.gov/doc/nhats.html).

The summary endpoint is used for the candidate population; the object-detail
endpoint is used to retrieve the two documented trajectory opportunities
(minimum delta-v and minimum duration) for a single object.
"""
from __future__ import annotations

from app.core.config import NHATS_API
from app.services.http_client import FetchResult, fetch_json

SUMMARY_FIELDS = [
    "des", "fullname", "orbit_id", "h", "min_size", "max_size", "size",
    "size_sigma", "occ", "min_dv", "min_dur", "n_via_traj", "obs_start",
    "obs_end", "obs_mag", "obs_flag", "radar_obs_a", "radar_snr_a",
    "radar_obs_g", "radar_snr_g",
]

DETAIL_TRAJECTORY_FIELDS = [
    "tid", "dv_total", "dur_total", "dur_out", "dur_at", "dur_ret", "launch",
    "c3", "v_dep_earth", "dec_dep", "vrel_arr_neo", "vrel_dep_neo",
    "v_arr_earth", "dec_arr", "vrel_arr_earth", "dv_dep_park",
]


def fetch_summary(params: dict) -> FetchResult:
    """Mode S: summary records for all NHATS objects matching the constraints.

    The API reports ``count`` separately from the returned ``data``. If those
    disagree the response is truncated (or otherwise incomplete); acquisition
    fails rather than silently analysing only part of the requested population.
    """
    result = fetch_json(NHATS_API, params)
    payload = result.payload
    if "data" not in payload and "count" not in payload:
        raise ValueError("unexpected NHATS summary payload (no count/data)")
    rows = payload.get("data") or []
    if "count" in payload:
        reported = int(payload.get("count") or 0)
        if reported != len(rows):
            raise ValueError(
                f"NHATS response incomplete: reported count {reported} but returned {len(rows)} rows"
            )
    if rows == [] and payload.get("count") not in (None, 0, "0"):
        raise ValueError("NHATS reported a non-zero count but returned no rows")
    return result


def fetch_object_detail(des: str, params: dict) -> FetchResult:
    """Mode O: detail record including both trajectory opportunities."""
    query = dict(params)
    query["des"] = des
    return fetch_json(NHATS_API, query)


def normalise_opportunities(detail: dict) -> list[dict]:
    """Extract the two documented opportunities without mixing their values."""
    out = []
    for label, key in (("minimum_delta_v", "min_dv_traj"), ("minimum_duration", "min_dur_traj")):
        traj = detail.get(key)
        if not isinstance(traj, dict):
            continue
        out.append(
            {
                "kind": label,
                "trajectory_id": traj.get("tid"),
                "delta_v_km_s": _num(traj.get("dv_total")),
                "duration_days": _num(traj.get("dur_total")),
                "duration_outbound_days": _num(traj.get("dur_out")),
                "duration_at_asteroid_days": _num(traj.get("dur_at")),
                "duration_return_days": _num(traj.get("dur_ret")),
                "launch_date": traj.get("launch"),
                "c3_km2_s2": _num(traj.get("c3")),
                "v_departure_earth_km_s": _num(traj.get("v_dep_earth")),
                "declination_departure_deg": _num(traj.get("dec_dep")),
                "vrel_arrival_neo_km_s": _num(traj.get("vrel_arr_neo")),
                "vrel_departure_neo_km_s": _num(traj.get("vrel_dep_neo")),
                "v_arrival_earth_km_s": _num(traj.get("v_arr_earth")),
                "declination_arrival_deg": _num(traj.get("dec_arr")),
                "vrel_arrival_earth_km_s": _num(traj.get("vrel_arr_earth")),
                "delta_v_departure_parking_km_s": _num(traj.get("dv_dep_park")),
                "raw": traj,
            }
        )
    return out


def _num(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
