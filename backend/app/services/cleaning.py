"""Scientific preprocessing: parsing, validation, matching and derived values.

Rules enforced here
-------------------
* Missing values stay missing (``None``); they are never replaced by zero.
* A diameter is only reported when a published value, a computable H+albedo
  estimate, or a documented NHATS size range exists.
* Published diameters take precedence over estimates; the source and method are
  stored on every candidate.
* Records failing range validation are retained for the audit trail but their
  invalid field is cleared and flagged.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone

from app.services import units

# Validation ranges (inclusive lower, exclusive upper where noted).
RANGES = {
    "min_dv_km_s": (0.0, 30.0),
    "min_dv_duration_days": (0.0, 3000.0),
    "diameter_km": (0.0, 2000.0),
    "h_mag": (-5.0, 40.0),
    "albedo": (0.0, 1.0),
}
OCC_RANGE = (0, 9)

AUDITED_FIELDS = [
    "min_dv_km_s",
    "min_dv_duration_days",
    "diameter_km",
    "occ",
    "h_mag",
    "albedo",
]


def to_float(value) -> float | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        v = float(value)
        return v if math.isfinite(v) else None
    text = str(value).strip()
    if not text or text.lower() in {"null", "none", "nan", "--"}:
        return None
    try:
        v = float(text)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def to_int(value) -> int | None:
    v = to_float(value)
    if v is None:
        return None
    return int(round(v))


def canonical_designation(value: str | None) -> str:
    """Normalise an asteroid designation for matching (not for display)."""
    if not value:
        return ""
    text = str(value).upper().replace("\u00a0", " ")
    text = re.sub(r"\(|\)", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    # Numbered objects may appear zero-padded; compare on the integer form.
    if re.fullmatch(r"\d{1,7}", text):
        return str(int(text))
    return text


def designation_keys(raw_des: str | None, fullname: str | None = None) -> set[str]:
    keys = set()
    if raw_des:
        keys.add(canonical_designation(raw_des))
    if fullname:
        text = str(fullname).strip()
        # "   433 Eros (A898 PA)" -> 433 ; "(2000 SG344)" -> 2000 SG344
        inner = re.findall(r"\(([^)]+)\)", text)
        for token in inner:
            keys.add(canonical_designation(token))
        head = text.split("(")[0].strip()
        number = re.match(r"^(\d+)", head)
        if number:
            keys.add(canonical_designation(number.group(1)))
    return {k for k in keys if k}


def estimate_diameter_km(h_mag: float | None, albedo: float | None) -> float | None:
    """D = 1329 / sqrt(p_V) * 10^(-H/5), diameter in km.

    Returns ``None`` when either input is missing or outside a physically
    meaningful range; an assumed albedo is never substituted.
    """
    h = to_float(h_mag)
    p = to_float(albedo)
    if h is None or p is None:
        return None
    if not (RANGES["h_mag"][0] < h < RANGES["h_mag"][1]):
        return None
    if not (RANGES["albedo"][0] < p < RANGES["albedo"][1]):
        return None
    return 1329.0 / math.sqrt(p) * 10 ** (-h / 5.0)


def estimate_diameter_sigma_km(diameter_km: float, h_sigma: float | None,
                               albedo: float | None, albedo_sigma: float | None) -> float | None:
    """First-order uncertainty propagation for the diameter estimate.

    dD/dH = -(ln10/5) D ; dD/dp = -(D / 2p)
    sigma_D = sqrt((0.4605 D sigma_H)^2 + (D sigma_p / 2p)^2)
    """
    if diameter_km is None or diameter_km <= 0:
        return None
    terms = []
    if h_sigma is not None and h_sigma > 0:
        terms.append((math.log(10) / 5.0 * diameter_km * h_sigma) ** 2)
    if albedo and albedo_sigma is not None and albedo_sigma > 0:
        terms.append((diameter_km * albedo_sigma / (2.0 * albedo)) ** 2)
    if not terms:
        return None
    return math.sqrt(sum(terms))


def _fmt(value) -> str:
    return "unknown" if value is None else str(value)


def resolve_diameter(sbdb_row: dict | None, nhats_row: dict) -> dict:
    """Resolve the best available diameter with an explicit provenance trail."""
    notes: list[str] = []
    h_sbdb = to_float((sbdb_row or {}).get("H"))
    albedo = to_float((sbdb_row or {}).get("albedo"))
    h_nhats = to_float(nhats_row.get("h"))
    h_used = h_sbdb if h_sbdb is not None else h_nhats

    published = to_float((sbdb_row or {}).get("diameter"))
    if published is not None and published > 0:
        return {
            "diameter_km": published,
            "diameter_sigma_km": None,
            "diameter_source": "sbdb_published",
            "diameter_method": (
                "Published effective diameter from the JPL SBDB physical-parameter table "
                "(measurement or published database estimate). Preferred over any derived value."
            ),
            "notes": ["diameter uncertainty not included in the bulk SBDB query"],
        }

    estimated = estimate_diameter_km(h_used, albedo)
    if estimated is not None:
        notes.append("albedo uncertainty from bulk query unavailable; sigma not propagated")
        return {
            "diameter_km": estimated,
            "diameter_sigma_km": None,
            "diameter_source": "estimated_h_albedo",
            "diameter_method": (
                "Derived with D = 1329 / sqrt(p_V) * 10^(-H/5) using SBDB H "
                f"({_fmt(h_used)}) and SBDB geometric albedo ({_fmt(albedo)})."
            ),
            "notes": notes,
        }

    lo_m = to_float(nhats_row.get("min_size"))
    hi_m = to_float(nhats_row.get("max_size"))
    if lo_m is not None and hi_m is not None and lo_m > 0 and hi_m > 0:
        lo_km = units.metres_to_km(min(lo_m, hi_m))
        hi_km = units.metres_to_km(max(lo_m, hi_m))
        midpoint = (lo_km + hi_km) / 2.0
        return {
            "diameter_km": midpoint,
            "diameter_sigma_km": (hi_km - lo_km) / 2.0,
            "diameter_source": "nhats_size_range_midpoint",
            "diameter_method": (
                "NHATS reports a plausible size interval (metres) derived by JPL from the "
                "object's absolute magnitude under assumed albedo bounds. The midpoint is a "
                "derived estimate, not a measurement; the half-range is used as a conservative "
                "uncertainty bound."
            ),
            "notes": notes + ["derived from assumed albedo bounds"],
        }

    return {
        "diameter_km": None,
        "diameter_sigma_km": None,
        "diameter_source": None,
        "diameter_method": "No published diameter, no valid H/albedo pair, and no NHATS size range.",
        "notes": notes + ["diameter unavailable"],
    }


def _validate_field(candidate: dict, field: str, flags: list[str]) -> None:
    value = candidate.get(field)
    if value is None:
        return
    lo, hi = RANGES[field]
    if not (lo < float(value) < hi):
        flags.append(f"invalid_range:{field}={value}")
        candidate[field] = None


def build_candidate(nhats_row: dict, sbdb_row: dict | None) -> dict:
    """Merge one NHATS record with its matched SBDB row into a candidate dict."""
    flags: list[str] = []
    des = str(nhats_row.get("des") or "").strip()
    fullname = str(nhats_row.get("fullname") or des).strip()

    min_dv_obj = nhats_row.get("min_dv") or {}
    min_dur_obj = nhats_row.get("min_dur") or {}

    candidate = {
        "des": des,
        "fullname": fullname,
        "spkid": str(sbdb_row.get("spkid")) if (sbdb_row or {}).get("spkid") else None,
        "orbit_class": (sbdb_row or {}).get("class"),
        "neo": True if sbdb_row else None,
        "pha": (bool(sbdb_row.get("pha")) if sbdb_row and sbdb_row.get("pha") is not None else None),
        "h_mag": to_float((sbdb_row or {}).get("H")) if (sbdb_row or {}).get("H") is not None else to_float(nhats_row.get("h")),
        "h_sigma": None,
        "albedo": to_float((sbdb_row or {}).get("albedo")),
        "albedo_sigma": None,
        "min_dv_km_s": to_float(min_dv_obj.get("dv")),
        "min_dv_duration_days": to_int(min_dv_obj.get("dur")),
        "min_duration_days": to_int(min_dur_obj.get("dur")),
        "min_duration_dv_km_s": to_float(min_dur_obj.get("dv")),
        "occ": to_int(nhats_row.get("occ")),
        "sbdb_condition_code": to_int((sbdb_row or {}).get("condition_code")),
        "orbit_id": str(nhats_row.get("orbit_id")) if nhats_row.get("orbit_id") is not None else None,
        "n_via_traj": to_int(nhats_row.get("n_via_traj")),
        "obs_mag": to_float(nhats_row.get("obs_mag")),
        "obs_flag": (nhats_row.get("obs_flag") or "").strip() or None,
        "radar_obs_a": nhats_row.get("radar_obs_a"),
        "radar_snr_a": to_float(nhats_row.get("radar_snr_a")),
        "radar_obs_g": nhats_row.get("radar_obs_g"),
        "radar_snr_g": to_float(nhats_row.get("radar_snr_g")),
        "matched_sbdb": sbdb_row is not None,
        "raw_nhats": {
            k: nhats_row.get(k)
            for k in ("des", "fullname", "h", "min_size", "max_size", "occ", "min_dv",
                      "min_dur", "n_via_traj", "obs_start", "obs_end", "obs_mag",
                      "obs_flag", "orbit_id", "radar_obs_a", "radar_snr_a",
                      "radar_obs_g", "radar_snr_g")
        },
        "raw_sbdb": sbdb_row or {},
    }

    diameter = resolve_diameter(sbdb_row, nhats_row)
    candidate.update(
        {
            "diameter_km": diameter["diameter_km"],
            "diameter_sigma_km": diameter["diameter_sigma_km"],
            "diameter_source": diameter["diameter_source"],
            "diameter_method": diameter["diameter_method"],
            "diameter_min_km": units.metres_to_km(to_float(nhats_row.get("min_size"))),
            "diameter_max_km": units.metres_to_km(to_float(nhats_row.get("max_size"))),
        }
    )
    for note in diameter["notes"]:
        flags.append(note)

    for key in RANGES:
        _validate_field(candidate, key, flags)
    if candidate["occ"] is not None and not (OCC_RANGE[0] <= candidate["occ"] <= OCC_RANGE[1]):
        flags.append(f"invalid_range:occ={candidate['occ']}")
        candidate["occ"] = None

    if not candidate["matched_sbdb"]:
        flags.append("no_sbdb_match")
    if candidate["diameter_source"] in ("estimated_h_albedo", "nhats_size_range_midpoint"):
        flags.append("derived_diameter")
    if candidate["diameter_source"] == "nhats_size_range_midpoint":
        flags.append("diameter_from_assumed_albedo_bounds")
    if candidate["diameter_km"] and candidate["diameter_sigma_km"]:
        if candidate["diameter_sigma_km"] / candidate["diameter_km"] > 0.4:
            flags.append("wide_diameter_uncertainty")
    if candidate["occ"] is None:
        flags.append("occ_missing")
    elif candidate["sbdb_condition_code"] is not None and candidate["occ"] != candidate["sbdb_condition_code"]:
        flags.append(
            f"occ_source_disagreement:NHATS={candidate['occ']},SBDB={candidate['sbdb_condition_code']}"
        )
    if candidate["occ"] is not None and candidate["occ"] >= 6:
        flags.append("high_orbit_uncertainty")
    if candidate["albedo"] is None:
        flags.append("albedo_missing")
    if candidate["h_sigma"] is None:
        flags.append("h_uncertainty_unavailable")

    missing = [f for f in AUDITED_FIELDS if candidate.get(f) is None]
    candidate["missing_fields"] = missing
    candidate["completeness"] = (len(AUDITED_FIELDS) - len(missing)) / len(AUDITED_FIELDS)
    candidate["quality_flags"] = sorted(set(flags))

    # Core-model eligibility: all three non-exploratory criteria present.
    core_missing = [f for f in ("min_dv_km_s", "min_dv_duration_days", "diameter_km")
                    if candidate.get(f) is None]
    if core_missing:
        candidate["exclusion_reason"] = "missing core criterion: " + ", ".join(core_missing)
    else:
        candidate["exclusion_reason"] = None
    return candidate


def build_sbdb_index(rows: list[dict]) -> tuple[dict[str, dict], int]:
    index: dict[str, dict] = {}
    for row in rows:
        keys = designation_keys(str(row.get("pdes")) if row.get("pdes") is not None else None,
                                row.get("full_name"))
        for key in keys:
            index.setdefault(key, row)
    return index, len(index)


def match_and_build(nhats_rows: list[dict], sbdb_rows: list[dict]) -> dict:
    """Match, deduplicate, clean and describe the population."""
    sbdb_index, sbdb_key_count = build_sbdb_index(sbdb_rows)
    seen: dict[str, int] = {}
    duplicates: list[dict] = []
    candidates: list[dict] = []
    exclusions: list[dict] = []
    unmatched = 0

    for row in nhats_rows:
        des = str(row.get("des") or "").strip()
        key = canonical_designation(des)
        if key in seen:
            duplicates.append({"des": des, "reason": "duplicate designation in NHATS payload"})
            continue
        seen[key] = 1
        matched = None
        for candidate_key in designation_keys(des, row.get("fullname")):
            if candidate_key in sbdb_index:
                matched = sbdb_index[candidate_key]
                break
        if matched is None:
            unmatched += 1
        candidate = build_candidate(row, matched)
        if candidate["exclusion_reason"]:
            exclusions.append(
                {
                    "des": candidate["des"],
                    "fullname": candidate["fullname"],
                    "reason": candidate["exclusion_reason"],
                    "missing_fields": candidate["missing_fields"],
                }
            )
        candidates.append(candidate)

    matched_count = sum(1 for c in candidates if c["matched_sbdb"])
    eligible = [c for c in candidates if not c["exclusion_reason"]]
    missing_counts = {
        field: sum(1 for c in candidates if c.get(field) is None) for field in AUDITED_FIELDS
    }
    diameter_sources: dict[str, int] = {}
    for c in candidates:
        key = c["diameter_source"] or "unavailable"
        diameter_sources[key] = diameter_sources.get(key, 0) + 1
    flag_counts: dict[str, int] = {}
    for c in candidates:
        for flag in c["quality_flags"]:
            flag_counts[flag] = flag_counts.get(flag, 0) + 1

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "nhats_records": len(nhats_rows),
        "sbdb_records": len(sbdb_rows),
        "sbdb_index_keys": sbdb_key_count,
        "matched_records": matched_count,
        "match_rate": round(matched_count / len(candidates), 6) if candidates else 0.0,
        "unmatched_nhats_records": unmatched,
        "duplicates_removed": len(duplicates),
        "duplicate_details": duplicates[:50],
        "excluded_records": len(exclusions),
        "eligible_records": len(eligible),
        "missing_by_criterion": missing_counts,
        "diameter_sources": diameter_sources,
        "quality_flag_counts": dict(sorted(flag_counts.items(), key=lambda kv: -kv[1])),
        "exclusions": exclusions,
    }
    return {"candidates": candidates, "exclusions": exclusions, "validation": report}
