"""Tests for the NeoWs tracker normalisation, caching and validation.

Network access is never used here: the one function that performs the HTTP call
is monkeypatched, so these tests exercise the same parsing and accounting code
the live endpoint uses.
"""
from __future__ import annotations

from datetime import date

import pytest

from app.services import horizons, tracker
from app.services.http_client import ApiError


class FakeResult:
    def __init__(self, payload: dict, url: str = tracker.NEO_FEED_ENDPOINT):
        self.payload = payload
        self._url = url

    def meta(self) -> dict:
        return {
            "url": self._url,
            "params": {"api_key": "SECRET", "start_date": "2030-01-01"},
            "retrieved_at": "2030-01-01T00:00:00+00:00",
            "status_code": 200,
            "attempts": 1,
            "elapsed_ms": 12,
            "checksum_sha256": "a" * 64,
            "bytes": 100,
            "version": None,
            "source": None,
        }


def neo(neo_id: str, name: str, *, pha: bool = False, diameter=(0.01, 0.02)):
    return {
        "id": neo_id,
        "neo_reference_id": neo_id,
        "name": name,
        "nasa_jpl_url": f"https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr={neo_id}",
        "absolute_magnitude_h": 24.1,
        "estimated_diameter": {
            "kilometers": {
                "estimated_diameter_min": diameter[0] if diameter else None,
                "estimated_diameter_max": diameter[1] if diameter else None,
            }
        },
        "is_potentially_hazardous_asteroid": pha,
        "is_sentry_object": False,
        "close_approach_data": [
            {
                "close_approach_date": "2030-01-01",
                "close_approach_date_full": "2030-Jan-01 12:00",
                "epoch_date_close_approach": 1893456000000,
                "relative_velocity": {
                    "kilometers_per_second": "12.5",
                    "kilometers_per_hour": "45000",
                },
                "miss_distance": {
                    "astronomical": "0.05",
                    "kilometers": "7479893.5",
                    "lunar": "19.45",
                },
                "orbiting_body": "Earth",
            }
        ],
    }


def feed_payload() -> dict:
    bad = neo("9", "(Bad)")
    bad["close_approach_data"][0]["relative_velocity"]["kilometers_per_second"] = None
    return {
        "element_count": 3,
        "near_earth_objects": {
            "2030-01-01": [neo("1", "(2030 AB)", pha=True), neo("2", "(2030 CD)", diameter=None), bad],
        },
    }


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(tracker, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(horizons, "CACHE_DIR", tmp_path / "horizons")
    monkeypatch.setattr(tracker, "NASA_API_KEY", "DEMO_KEY")


def test_feed_normalises_measurements_and_flags_missing(monkeypatch):
    monkeypatch.setattr(tracker, "_fetch_feed_window", lambda s, e: FakeResult(feed_payload()))
    result = tracker.fetch_feed("2030-01-01", "2030-01-03")

    assert result["kind"] == "neo_feed"
    assert result["counts"]["approaches"] == 2
    assert result["counts"]["unique_objects"] == 2
    assert result["counts"]["pha_approaches"] == 1
    assert result["counts"]["rejected_records"] == 1
    assert result["validation"]["rejected_records"] == 1
    assert result["window"]["days"] == 3
    assert result["source"]["api_key_mode"] == "DEMO_KEY"
    # The key must never leak into provenance.
    assert "SECRET" not in str(result)

    pha, no_diameter = result["approaches"][0], result["approaches"][1]
    assert pha["is_pha"] is True
    assert pha["velocity_km_s"] == 12.5
    assert pha["miss_distance_au"] == 0.05
    assert pha["diameter_mean_km"] == pytest.approx(0.015)
    assert pha["data_quality"]["diameter"] == "estimated_range"
    assert no_diameter["diameter_mean_km"] is None
    assert "diameter" in no_diameter["missing_fields"]
    assert no_diameter["data_quality"]["diameter"] == "missing"
    assert result["missing_fields"]["diameter"] == 1
    assert result["position_summary"]["total"] == 2
    assert result["position_summary"]["pending"] == 2
    assert result["approaches"][0]["position"]["status"] == "pending"
    assert result["completeness"]["raw_approaches"] == 3
    assert result["completeness"]["normalised_approaches"] == 2
    assert result["completeness"]["rejected_records"] == 1
    assert result["completeness"]["complete"] is False


def test_closest_extreme_is_nearest_distance_not_earliest_time(monkeypatch):
    payload = feed_payload()
    late = neo("3", "(2030 EF)")
    late["close_approach_data"][0]["epoch_date_close_approach"] = 1893542400000  # one day later
    late["close_approach_data"][0]["miss_distance"] = {
        "astronomical": "0.001",
        "kilometers": "149597.9",
        "lunar": "0.39",
    }
    late["close_approach_data"][0]["relative_velocity"]["kilometers_per_second"] = "8.0"
    payload["near_earth_objects"]["2030-01-01"].append(late)
    monkeypatch.setattr(tracker, "_fetch_feed_window", lambda s, e: FakeResult(payload))
    result = tracker.fetch_feed("2030-01-01", "2030-01-03")
    assert result["extremes"]["closest"]["neo_id"] == "3"
    assert result["extremes"]["closest"]["miss_distance_au"] == 0.001
    assert result["counts"]["within_one_lunar_distance"] == 1
    assert "collide" in result["disclaimer"]


def test_feed_splits_requests_into_seven_day_windows(monkeypatch):
    calls: list[tuple[date, date]] = []

    def fake(start, end):
        calls.append((start, end))
        payload = feed_payload()
        payload["near_earth_objects"] = {}
        payload["element_count"] = 0
        return FakeResult(payload)

    monkeypatch.setattr(tracker, "_fetch_feed_window", fake)
    result = tracker.fetch_feed("2030-01-01", "2030-01-15")
    assert result["counts"]["approaches"] == 0
    assert calls == [
        (date(2030, 1, 1), date(2030, 1, 7)),
        (date(2030, 1, 8), date(2030, 1, 14)),
        (date(2030, 1, 15), date(2030, 1, 15)),
    ]


def test_feed_cache_avoids_second_fetch(monkeypatch):
    calls = {"n": 0}

    def fake(start, end):
        calls["n"] += 1
        return FakeResult(feed_payload())

    monkeypatch.setattr(tracker, "_fetch_feed_window", fake)
    first = tracker.fetch_feed("2030-01-01", "2030-01-03")
    second = tracker.fetch_feed("2030-01-01", "2030-01-03")
    assert calls["n"] == 1
    assert first["cached"] is False
    assert second["cached"] is True


def test_feed_falls_back_to_stale_cache_when_refresh_fails(monkeypatch):
    monkeypatch.setattr(tracker, "_fetch_feed_window", lambda s, e: FakeResult(feed_payload()))
    tracker.fetch_feed("2030-01-01", "2030-01-03")

    def failing(start, end):
        raise ApiError("rate limit", status=429)

    monkeypatch.setattr(tracker, "_fetch_feed_window", failing)
    result = tracker.fetch_feed("2030-01-01", "2030-01-03", refresh=True)
    assert result["stale"] is True
    assert result["counts"]["approaches"] == 2
    assert result["coverage"]["stale_windows"] == 1
    assert result["coverage"]["complete"] is True
    assert any("cached" in w.lower() for w in result["warnings"])
    assert any("cache fallback" in w.lower() for w in result["warnings"])


def test_feed_rejects_invalid_dates_and_overlong_ranges():
    with pytest.raises(ValueError):
        tracker.fetch_feed("2014-12-31", "2015-01-02")
    with pytest.raises(ValueError):
        tracker.fetch_feed("2030-01-10", "2030-01-01")
    with pytest.raises(ValueError):
        tracker.fetch_feed("2030-01-01", "2030-03-01")
    with pytest.raises(ValueError):
        tracker.fetch_feed("not-a-date", "2030-01-02")


def test_feed_raises_actionable_error_when_all_windows_fail(monkeypatch):
    def failing(start, end):
        raise ApiError("429 Too Many Requests", status=429)

    monkeypatch.setattr(tracker, "_fetch_feed_window", failing)
    with pytest.raises(tracker.TrackerError) as exc:
        tracker.fetch_feed("2030-02-01", "2030-02-03")
    assert "NASA_API_KEY" in str(exc.value)
    assert "rate limit" in str(exc.value).lower()


def test_partial_window_failure_is_explicit_and_never_filled(monkeypatch):
    def fake(start, end):
        if start == date(2030, 1, 1):
            return FakeResult(feed_payload())
        raise ApiError("upstream returned HTTP 429", status=429)

    monkeypatch.setattr(tracker, "_fetch_feed_window", fake)
    result = tracker.fetch_feed("2030-01-01", "2030-01-14")
    assert result["counts"]["approaches"] == 2
    assert result["coverage"]["api_windows"] == 2
    assert result["coverage"]["failed_windows"] == 1
    assert result["coverage"]["partial"] is True
    assert result["coverage"]["complete"] is False
    assert result["completeness"]["complete"] is False
    assert result["coverage"]["failed_ranges"][0]["start_date"] == "2030-01-08"
    assert any("2030-01-08" in w and "invented" in w for w in result["warnings"])
    assert result["counts"]["rejected_records"] == 1


def test_api_reports_rate_limit_as_502_with_actionable_detail(client, monkeypatch, tmp_path):
    def failing(start, end):
        raise ApiError("upstream returned HTTP 429", status=429)

    monkeypatch.setattr(tracker, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(tracker, "_fetch_feed_window", failing)
    response = client.get("/api/tracker/feed?start_date=2030-01-01&end_date=2030-01-03")
    assert response.status_code == 502
    detail = response.json()["detail"]
    assert "rate limit" in detail.lower()
    assert "NASA_API_KEY" in detail
    assert "No observations were generated" in detail


def test_feed_detects_element_count_mismatch(monkeypatch):
    payload = feed_payload()
    payload["near_earth_objects"]["2030-01-01"] = payload["near_earth_objects"]["2030-01-01"][:1]
    monkeypatch.setattr(tracker, "_fetch_feed_window", lambda s, e: FakeResult(payload))
    result = tracker.fetch_feed("2030-01-01", "2030-01-03")
    assert result["completeness"]["complete"] is False
    assert result["completeness"]["element_count_checked"] == 1
    assert result["completeness"]["element_count_mismatches"] == [{
        "start_date": "2030-01-01",
        "end_date": "2030-01-03",
        "reported": 3,
        "returned_unique_objects": 1,
    }]
    assert any("element_count mismatch" in w for w in result["warnings"])


def test_api_object_rate_limit_is_actionable(client, monkeypatch):
    def limited(neo_id):
        raise ApiError("upstream returned HTTP 429", status=429)

    monkeypatch.setattr(tracker, "_fetch_object", limited)
    response = client.get("/api/tracker/neo/999999998")
    assert response.status_code == 502
    detail = response.json()["detail"].lower()
    assert "rate limit" in detail
    assert "nasa_api_key" in detail


def test_api_returns_404_for_unknown_neows_object(client, monkeypatch):
    def missing(neo_id):
        raise ApiError("upstream returned HTTP 404", status=404)

    monkeypatch.setattr(tracker, "_fetch_object", missing)
    response = client.get("/api/tracker/neo/999999999")
    assert response.status_code == 404
    assert "no object with id 999999999" in response.json()["detail"]


def test_object_detail_includes_orbital_elements_and_all_approaches(monkeypatch):
    payload = neo("42", "(2030 XY)", pha=True)
    payload["orbital_data"] = {
        "orbit_id": "12",
        "orbit_determination_date": "2029-12-01 00:00:00",
        "first_observation_date": "2029-01-01",
        "last_observation_date": "2029-12-01",
        "data_arc_in_days": 334,
        "observations_used": 55,
        "orbit_uncertainty": 2,
        "minimum_orbit_intersection": "0.0123",
        "eccentricity": "0.41",
        "semi_major_axis": "1.2",
        "inclination": "7.5",
        "ascending_node_longitude": "120.1",
        "orbital_period": "480.5",
        "perihelion_distance": "0.7",
        "aphelion_distance": "1.7",
        "mean_anomaly": "33.2",
        "mean_motion": "0.75",
        "orbit_class": {
            "orbit_class_type": "APO",
            "orbit_class_description": "Apollo",
            "orbit_class_range": "a > 1.0 AU",
        },
    }
    monkeypatch.setattr(
        tracker,
        "_fetch_object",
        lambda neo_id: FakeResult(payload, tracker.NEO_OBJECT_ENDPOINT + "/42"),
    )
    detail = tracker.fetch_object("42")
    assert detail["object"]["is_pha"] is True
    assert detail["orbital_data"]["orbit_class_type"] == "APO"
    assert detail["orbital_data"]["elements"]["semi_major_axis_au"] == 1.2
    assert detail["orbital_data"]["elements"]["inclination_deg"] == 7.5
    assert len(detail["close_approaches"]) == 1
    assert detail["cached"] is False
    assert "SECRET" not in str(detail)

    cached = tracker.fetch_object("42")
    assert cached["cached"] is True
    assert cached["stale"] is False

    monkeypatch.setattr(tracker, "_age_seconds", lambda record: tracker.DETAIL_TTL_SECONDS + 1)
    monkeypatch.setattr(
        tracker,
        "_fetch_object",
        lambda neo_id: (_ for _ in ()).throw(ApiError("upstream returned HTTP 429", status=429)),
    )
    stale = tracker.fetch_object("42")
    assert stale["cached"] is True
    assert stale["stale"] is True
    assert any("last verified cache" in note for note in stale["data_notes"])


def test_object_detail_rejects_non_numeric_id():
    with pytest.raises(ValueError):
        tracker.fetch_object("../../etc/passwd")
