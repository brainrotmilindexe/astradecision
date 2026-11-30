"""Tests for JPL Horizons Earth-fixed sub-point resolution."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.services import horizons
from app.services.http_client import ApiError


class FakeResult:
    def __init__(self, text: str):
        self.payload = {"result": text, "signature": {"source": "JPL Horizons"}}
        self.retrieved_at = "2026-11-29T00:00:00+00:00"


EPHEMERIS = """
Target body name: (2016 CE30)                     {source: JPL#23}
Center body name: Earth (399)                     {source: DE441}
*******************************************************************************
$$SOE
 2026-Nov-29 02:04, , ,    71.81714,   58.75435,
 2026-Nov-29 02:05, , ,    71.81678,   58.75434,
 2026-Nov-29 02:06, , ,    71.81641,   58.75433,
$$EOE
*******************************************************************************
"""


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(horizons, "CACHE_DIR", tmp_path)


def test_target_query_handles_numbered_and_provisional_designations():
    assert horizons.target_query("504680 (2009 EO2)") == "504680"
    assert horizons.target_query("(2016 CE30)") == "2016 CE30"
    assert horizons.target_query("1998 KY26") == "1998 KY26"
    assert horizons.target_query("2016") == "2016"
    assert horizons.target_query("bad; rm -rf") is None
    assert horizons.target_query("quoted'name") is None
    assert horizons.target_query("") is None


def test_horizons_command_uses_correct_designation_form(monkeypatch):
    captured: list[str] = []

    def fake_fetch(url, params, **kwargs):
        captured.append(params["COMMAND"])
        return FakeResult(EPHEMERIS)

    monkeypatch.setattr(horizons, "fetch_json", fake_fetch)
    horizons._fetch_horizons("504680", 1795910700000)
    horizons._fetch_horizons("2016 CE30", 1795910700000)
    assert captured == ["'504680;'", "'DES=2016 CE30;'"]


def test_gmst_matches_j2000_reference():
    value = horizons.gmst_deg(datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc))
    assert value == pytest.approx(280.4606, abs=0.01)


def test_subpoint_rotates_ra_by_gmst_and_preserves_declination():
    when = datetime(2026, 11, 29, 2, 5, tzinfo=timezone.utc)
    theta = horizons.gmst_deg(when)
    lat, lon = horizons.subpoint_from_radec((theta + 30) % 360, 41.5, when)
    assert lat == pytest.approx(41.5)
    assert lon == pytest.approx(30.0, abs=1e-9)

    lat, lon = horizons.subpoint_from_radec((theta - 30) % 360, -12.0, when)
    assert lat == pytest.approx(-12.0)
    assert lon == pytest.approx(-30.0, abs=1e-9)


def test_parse_ephemeris_extracts_middle_radec_and_target_name():
    parsed = horizons._parse_ephemeris(EPHEMERIS)
    assert parsed is not None
    ra, dec, name = parsed
    assert ra == pytest.approx(71.81678)
    assert dec == pytest.approx(58.75434)
    assert name == "(2016 CE30)"
    assert horizons._parse_ephemeris("no markers here") is None
    assert horizons._parse_ephemeris("$$SOE\n$$EOE\n") is None


def test_fetch_subpoint_resolves_and_caches(monkeypatch):
    calls = {"n": 0}

    def fake(target, epoch_ms):
        calls["n"] += 1
        return FakeResult(EPHEMERIS)

    monkeypatch.setattr(horizons, "_fetch_horizons", fake)
    result = horizons.fetch_subpoint("2016 CE30", 1795910700000)
    assert result["status"] == "resolved"
    assert result["derived"] is True
    assert result["method"] == "horizons_geocentric_astrometric_radec"
    assert result["resolved_target"] == "(2016 CE30)"
    assert -90 <= result["lat_deg"] <= 90
    assert -180 <= result["lon_deg"] <= 180
    assert result["cached"] is False
    assert calls["n"] == 1

    second = horizons.fetch_subpoint("2016 CE30", 1795910700000)
    assert second["status"] == "resolved"
    assert second["cached"] is True
    assert calls["n"] == 1


def test_horizons_failure_is_cached_and_reported(monkeypatch):
    calls = {"n": 0}

    def failing(target, epoch_ms):
        calls["n"] += 1
        raise ApiError("rate limited", status=429)

    monkeypatch.setattr(horizons, "_fetch_horizons", failing)
    result = horizons.fetch_subpoint("2016 CE30", 1795910700000)
    assert result["status"] == "unavailable"
    assert "rate limited" in result["reason"]
    assert calls["n"] == 1

    second = horizons.fetch_subpoint("2016 CE30", 1795910700000)
    assert second["status"] == "unavailable"
    assert second["cached"] is True
    assert calls["n"] == 1


def test_cached_and_pending_states_never_hit_the_network(monkeypatch):
    def should_not_run(*args, **kwargs):  # pragma: no cover - failure path
        raise AssertionError("network access is not allowed here")

    monkeypatch.setattr(horizons, "_fetch_horizons", should_not_run)
    pending = horizons.cached_subpoint("2016 CE30", 1795910700000)
    assert pending["status"] == "pending"

    approaches = [
        {
            "des": "2016 CE30",
            "epoch_ms": 1795910700000,
            "position": pending,
        },
        {
            "des": "",
            "epoch_ms": 1,
            "position": horizons.cached_subpoint("", 1),
        },
    ]
    summary = horizons.position_summary(approaches)
    assert summary == {
        "total": 2,
        "resolved": 0,
        "pending": 1,
        "unavailable": 1,
        "source": "JPL Horizons System",
    }


def test_queue_missing_does_not_queue_resolved_or_unavailable(monkeypatch):
    submitted: list[str] = []

    class FakeExecutor:
        def submit(self, fn, *args):
            submitted.append(args[0])

    monkeypatch.setattr(horizons, "_EXECUTOR", FakeExecutor())
    monkeypatch.setattr(horizons, "_INFLIGHT", set())
    approaches = [
        {"des": "2016 CE30", "epoch_ms": 1, "position": {"status": "resolved"}},
        {"des": "2016 CE30", "epoch_ms": 2, "position": {"status": "unavailable"}},
        {"des": "2016 CE30", "epoch_ms": 3, "position": {"status": "pending"}},
    ]
    queued = horizons.queue_missing(approaches)
    assert queued == 1
    assert submitted == ["2016 CE30"]
