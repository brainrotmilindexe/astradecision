"""Tests for the broad NEO catalogue: classification, validation, storage and API.

The synthetic payloads in this file exist only to exercise rejection and parsing
logic. They are never stored in the application database and never displayed.
"""
from __future__ import annotations

import math

import pytest

from app.services import neo_catalog as nc


class TestOrbitGroupClassification:
    @pytest.mark.parametrize("a,q,ad,expected", [
        (1.458, 1.133, 1.78, "Amor"),      # 433 Eros
        (2.637, 1.196, 4.078, "Amor"),     # 719 Albert
        (0.922, 0.746, 1.098, "Aten"),
        (0.617, 0.617, 0.617, "Atira"),
        (1.0, 1.0, 1.0, "Apollo"),
        (1.2, 0.95, 1.45, "Apollo"),
    ])
    def test_group_from_elements(self, a, q, ad, expected):
        assert nc.classify_orbit_group(a, q, ad) == expected

    def test_boundary_amor_outer_limit(self):
        # q exactly at the Amor outer limit is no longer Amor by definition.
        assert nc.classify_orbit_group(1.5, 1.3, 1.7) == "Other"

    def test_missing_elements_fall_back_to_published_class(self):
        assert nc.classify_orbit_group(None, None, None, "APO") == "Apollo"
        assert nc.classify_orbit_group(None, None, None, "IEO") == "Atira"
        assert nc.classify_orbit_group(None, None, None, "XYZ") == "Other"

    def test_published_class_is_case_insensitive(self):
        assert nc.classify_orbit_group(None, None, None, "amo") == "Amor"


class TestOrbitalPeriod:
    def test_prefers_reported_period(self):
        assert nc.orbital_period_years(1.0, 365.25) == pytest.approx(1.0)
        assert nc.orbital_period_years(None, 730.5) == pytest.approx(2.0)

    def test_kepler_fallback(self):
        # P[yr] = a[AU]^1.5
        assert nc.orbital_period_years(1.0, None) == pytest.approx(1.0)
        assert nc.orbital_period_years(4.0, None) == pytest.approx(8.0)

    def test_absent_everything(self):
        assert nc.orbital_period_years(None, None) is None


class TestParsingAndValidation:
    def payload(self, rows, fields=None):
        return {
            "signature": {"source": "NASA/JPL SBDB (Small-Body DataBase) Query API", "version": "1.0"},
            "fields": fields or list(nc.QUERY_FIELDS),
            "data": rows,
            "count": len(rows),
        }

    def row(self, **overrides):
        base = {
            "spkid": "20000433", "pdes": "433", "name": "Eros", "class": "AMO",
            "H": "10.40", "diameter": "16.84", "albedo": "0.25", "a": "1.458",
            "e": "0.2229", "i": "10.83", "om": "304.3", "w": "178.9", "ma": "320.2",
            "q": "1.133", "ad": "1.78", "per": "643", "epoch": "2461200.5",
            "condition_code": "0", "pha": "N",
        }
        base.update(overrides)
        return [base[field] for field in nc.QUERY_FIELDS]

    def test_valid_row_is_accepted(self):
        records, report = nc.parse_payload(self.payload([self.row()]))
        assert report["rejected_rows"] == 0
        record = records[0]
        assert record["full_name"] == "(433) Eros"
        assert record["orbit_group"] == "Amor"
        assert record["period_years"] == pytest.approx(643 / 365.25)
        assert record["diameter_source"] == "sbdb_published"
        assert record["pha"] is False

    def test_missing_spkid_rejected(self):
        records, report = nc.parse_payload(self.payload([self.row(spkid=None)]))
        assert records == []
        assert report["rejection_reasons"]["missing_spkid"] == 1

    def test_missing_designation_rejected(self):
        _, report = nc.parse_payload(self.payload([self.row(pdes="")]))
        assert report["rejection_reasons"]["missing_designation"] == 1

    @pytest.mark.parametrize("field,value,reason", [
        ("a", "not-a-number", "non_numeric_elements"),
        ("a", "0", "invalid_semi_major_axis"),
        ("e", "1.4", "invalid_eccentricity"),
        ("i", "200", "invalid_inclination"),
        ("q", "-1", "invalid_perihelion"),
    ])
    def test_invalid_values_rejected(self, field, value, reason):
        _, report = nc.parse_payload(self.payload([self.row(**{field: value})]))
        assert report["rejection_reasons"][reason] == 1

    def test_duplicate_spkid_counted(self):
        _, report = nc.parse_payload(self.payload([self.row(), self.row()]))
        assert report["rejection_reasons"]["duplicate_spkid"] == 1

    def test_missing_optional_values_stay_null(self):
        records, _ = nc.parse_payload(self.payload([self.row(diameter=None, albedo="", H=None)]))
        record = records[0]
        assert record["diameter_km"] is None
        assert record["diameter_source"] == "unavailable"
        assert record["albedo"] is None
        assert "diameter_km" in record["missing_fields"]
        assert "albedo" in record["missing_fields"]

    def test_invalid_diameter_is_dropped_not_kept(self):
        records, _ = nc.parse_payload(self.payload([self.row(diameter="-4")]))
        assert records[0]["diameter_km"] is None

    def test_class_mismatch_is_flagged(self):
        # Published AMO but elements put q below the Earth-crossing limit.
        records, _ = nc.parse_payload(self.payload([self.row(**{"class": "AMO", "q": "0.9"})]))
        assert records[0]["orbit_group"] == "Apollo"
        assert records[0]["class_mismatch"] is True

    def test_statistics_are_computed_from_records(self):
        records, _ = nc.parse_payload(self.payload([self.row(), self.row(spkid="2000719", pdes="719")]))
        stats = nc.compute_statistics(records)
        assert stats["object_count"] == 2
        assert stats["by_group"]["Amor"] == 2
        assert stats["diameter_available"] == 2
        assert stats["diameter_coverage"] == 1.0
        assert sum(sum(h["counts"]) for h in stats["histograms"].values()) == 6  # 3 histograms * 2 records

    def test_empty_payload_refused_by_storage_guard(self):
        # store_catalog must never create a complete snapshot from nothing.
        class DummySession:
            def add(self, _): pass
            def flush(self): pass

        with pytest.raises(RuntimeError):
            nc.store_catalog(DummySession(), self.payload([]))


class TestCatalogApi:
    def test_status_endpoint(self, client):
        response = client.get("/api/catalog/status")
        assert response.status_code == 200
        body = response.json()
        assert "has_catalog" in body
        if body["has_catalog"]:
            assert body["catalog"]["object_count"] > 0
            assert body["catalog"]["endpoint"].startswith("https://ssd-api.jpl.nasa.gov/")

    def test_list_requires_catalog(self, client):
        status = client.get("/api/catalog/status").json()
        if not status["has_catalog"]:
            assert client.get("/api/catalog/objects").status_code == 404

    def test_pagination_and_shape(self, client):
        if not client.get("/api/catalog/status").json()["has_catalog"]:
            pytest.skip("catalogue not ingested")
        body = client.get("/api/catalog/objects", params={"page_size": 5}).json()
        assert len(body["objects"]) == 5
        assert body["page"] == 1 and body["page_size"] == 5
        assert body["total"] > 1000
        first = body["objects"][0]
        for key in ("spkid", "pdes", "orbit_group", "a_au", "e", "i_deg", "diameter_source"):
            assert key in first

    def test_group_filter_is_exclusive(self, client):
        if not client.get("/api/catalog/status").json()["has_catalog"]:
            pytest.skip("catalogue not ingested")
        body = client.get("/api/catalog/objects", params={"group": "Atira", "page_size": 200}).json()
        assert body["total"] > 0
        assert {row["orbit_group"] for row in body["objects"]} == {"Atira"}
        apollo = client.get("/api/catalog/objects", params={"group": "Apollo", "page_size": 50}).json()
        assert {row["orbit_group"] for row in apollo["objects"]} == {"Apollo"}

    def test_search_by_name_and_designation(self, client):
        if not client.get("/api/catalog/status").json()["has_catalog"]:
            pytest.skip("catalogue not ingested")
        named = client.get("/api/catalog/objects", params={"search": "Apophis"}).json()
        assert named["total"] == 1
        assert named["objects"][0]["pdes"] == "99942"
        numeric = client.get("/api/catalog/objects", params={"search": "99942"}).json()
        assert numeric["objects"][0]["name"] == "Apophis"

    def test_sort_diameter_descending_has_no_ascent(self, client):
        if not client.get("/api/catalog/status").json()["has_catalog"]:
            pytest.skip("catalogue not ingested")
        body = client.get("/api/catalog/objects", params={
            "sort": "diameter_km", "order": "desc", "page_size": 25, "has_diameter": True,
        }).json()
        values = [row["diameter_km"] for row in body["objects"]]
        assert values == sorted(values, reverse=True)
        assert all(value is not None for value in values)

    def test_nulls_sort_last(self, client):
        if not client.get("/api/catalog/status").json()["has_catalog"]:
            pytest.skip("catalogue not ingested")
        body = client.get("/api/catalog/objects", params={
            "sort": "diameter_km", "order": "asc", "page_size": 200,
        }).json()
        values = [row["diameter_km"] for row in body["objects"]]
        assert values[0] is not None  # some diameters exist, so they come first

    def test_invalid_sort_and_bounds(self, client):
        if not client.get("/api/catalog/status").json()["has_catalog"]:
            pytest.skip("catalogue not ingested")
        assert client.get("/api/catalog/objects", params={"sort": "nope"}).status_code == 422
        assert client.get("/api/catalog/objects", params={"min_diameter": 5, "max_diameter": 1}).status_code == 422
        assert client.get("/api/catalog/objects", params={"page_size": 5000}).status_code == 422

    def test_detail_and_missing_object(self, client):
        if not client.get("/api/catalog/status").json()["has_catalog"]:
            pytest.skip("catalogue not ingested")
        body = client.get("/api/catalog/objects/99942").json()
        assert body["object"]["name"] == "Apophis"
        assert body["derived"]["orbit_group"] in {"Apollo", "Amor", "Aten", "Atira"}
        assert body["provenance"]["source"].startswith("NASA/JPL SBDB")
        assert client.get("/api/catalog/objects/does-not-exist").status_code == 404

    def test_export_streams_csv_with_provenance(self, client):
        if not client.get("/api/catalog/status").json()["has_catalog"]:
            pytest.skip("catalogue not ingested")
        response = client.get("/api/catalog/export.csv", params={"group": "Atira"})
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/csv")
        lines = response.text.splitlines()
        assert lines[0].startswith("# source:")
        header = lines[5].split(",")
        assert header[:4] == ["spkid", "pdes", "name", "orbit_class"]
        assert len(lines) > 6

    def test_search_puts_exact_name_first(self, client):
        if not client.get("/api/catalog/status").json()["has_catalog"]:
            pytest.skip("catalogue not ingested")
        body = client.get("/api/catalog/objects", params={"search": "Eros", "page_size": 5}).json()
        assert body["objects"][0]["pdes"] == "433"
        assert body["objects"][0]["name"] == "Eros"

    def test_groups_endpoint_documents_thresholds(self, client):
        body = client.get("/api/catalog/groups").json()
        assert {d["name"] for d in body["definitions"]} == {"Apollo", "Amor", "Aten", "Atira"}
        assert math.isclose(body["thresholds_au"]["earth_perihelion"], 0.983)
