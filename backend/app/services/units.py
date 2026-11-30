"""Explicit unit conversions.

The two upstream sources disagree on length units: NHATS reports object size in
metres, SBDB publishes diameter in kilometres. Every conversion is performed
here exactly once and the original value is always retained alongside the
converted value.
"""
from __future__ import annotations

METRES_PER_KM = 1000.0
SECONDS_PER_DAY = 86400.0
DAYS_PER_YEAR = 365.25


def metres_to_km(value_m: float | None) -> float | None:
    if value_m is None:
        return None
    return float(value_m) / METRES_PER_KM


def km_to_metres(value_km: float | None) -> float | None:
    if value_km is None:
        return None
    return float(value_km) * METRES_PER_KM


def days_to_years(value_days: float | None) -> float | None:
    if value_days is None:
        return None
    return float(value_days) / DAYS_PER_YEAR


def years_to_days(value_years: float | None) -> float | None:
    if value_years is None:
        return None
    return float(value_years) * DAYS_PER_YEAR


def delta_v_km_s_to_m_s(value: float | None) -> float | None:
    if value is None:
        return None
    return float(value) * 1000.0


def round_trip_days(outbound: float | None, stay: float | None, inbound: float | None) -> float | None:
    """Sum a single opportunity's outbound / stay / return legs, if all present."""
    if outbound is None or stay is None or inbound is None:
        return None
    return float(outbound) + float(stay) + float(inbound)
