"""Tests for catalogue analytics, saved scenarios and report generation.

The catalogue tests skip when no catalogue has been ingested. The scenario and
report tests need a completed NHATS snapshot, which the shared test database
provides; they skip cleanly if it is absent.
"""
from __future__ import annotations

import pytest


def _has_catalog(client) -> bool:
    return bool(client.get("/api/catalog/status").json().get("has_catalog"))


def _has_dataset(client) -> bool:
    return bool(client.get("/api/data/status").json().get("has_data"))


class TestExploreVariables:
    def test_variables_are_documented_with_units(self, client):
        body = client.get("/api/explore/variables").json()
        keys = {v["key"] for v in body["variables"]}
        assert {"a_au", "e", "i_deg", "diameter_km"} <= keys
        for variable in body["variables"]:
            assert variable["label"] and variable["unit"]
            assert variable["kind"] in {"published", "derived"}
        assert "observed" in body["note"].lower()


class TestScatter:
    def test_scatter_returns_points_and_correlation(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/explore/scatter",
                          params={"x": "a_au", "y": "e", "limit": 500}).json()
        assert body["matched"] > 1000
        assert body["plotted"] <= 500
        assert len(body["points"]) == body["plotted"]
        assert body["correlation"]["n"] == body["matched"]
        assert -1.0 <= body["correlation"]["pearson"] <= 1.0
        assert body["fit"]["equation"].startswith("y = ")
        point = body["points"][0]
        assert point["spkid"] and point["full_name"]

    def test_group_filter_reduces_the_population(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        all_rows = client.get("/api/explore/scatter",
                              params={"x": "a_au", "y": "e"}).json()
        atira = client.get("/api/explore/scatter",
                           params={"x": "a_au", "y": "e", "group": "Atira"}).json()
        assert 0 < atira["matched"] < all_rows["matched"]
        assert {p["group"] for p in atira["points"]} == {"Atira"}

    def test_missing_diameter_is_excluded_not_zero(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/explore/scatter",
                          params={"x": "diameter_km", "y": "h_mag"}).json()
        assert body["matched"] < 5000  # most objects have no diameter
        assert all(p["x"] > 0 for p in body["points"])

    def test_same_variable_rejected(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        response = client.get("/api/explore/scatter", params={"x": "e", "y": "e"})
        assert response.status_code == 422

    def test_unknown_variable_rejected(self, client):
        response = client.get("/api/explore/scatter", params={"x": "colour", "y": "e"})
        assert response.status_code == 422

    def test_sampling_is_declared(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/explore/scatter", params={"x": "a_au", "y": "i_deg",
                                                          "limit": 100}).json()
        assert body["plotted"] <= 100
        assert "sample" in body["sampling"] or body["sampling"].startswith("all")


class TestPopulation:
    def test_population_reports_coverage_and_units(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/explore/population").json()
        assert body["object_count"] > 1000
        assert sum(body["by_group"].values()) >= body["object_count"]
        diameter = next(v for v in body["variables"] if v["key"] == "diameter_km")
        assert 0.0 <= diameter["coverage"] < 1.0
        assert diameter["missing"] > 0
        assert "observed" in body["note"].lower()

    def test_outliers_are_labelled_as_numerical(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/explore/population").json()
        assert "not a data error" in body["outlier_method"]


class TestSimilar:
    def test_neighbours_are_sorted_by_distance(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/explore/similar/99942", params={"k": 5}).json()
        assert body["target"]["pdes"] == "99942"
        distances = [row["distance"] for row in body["neighbours"]]
        assert distances == sorted(distances)
        assert len(distances) <= 5
        assert body["metric"]["population"] > 1000

    def test_unknown_object_returns_404(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        assert client.get("/api/explore/similar/nope-nope").status_code == 404


class TestScenarios:
    def payload(self, name="Test scenario"):
        return {
            "name": name,
            "description": "created by the test suite",
            "criteria": ["delta_v", "duration", "diameter"],
            "weights": {"delta_v": 0.5, "duration": 0.25, "diameter": 0.25},
            "normalization": "minmax",
            "filters": {},
        }

    def test_create_list_and_delete(self, client):
        created = client.post("/api/scenarios", json=self.payload("Delete me"))
        assert created.status_code == 201
        uid = created.json()["uid"]
        assert created.json()["weights"]["delta_v"] == 0.5
        listed = client.get("/api/scenarios").json()
        assert any(row["uid"] == uid for row in listed["scenarios"])
        assert client.delete(f"/api/scenarios/{uid}").json()["deleted"] == uid
        assert client.get(f"/api/scenarios/{uid}").status_code == 404

    def test_weights_must_sum_to_one(self, client):
        body = self.payload()
        body["weights"] = {"delta_v": 0.5, "duration": 0.5, "diameter": 0.5}
        assert client.post("/api/scenarios", json=body).status_code == 422

    def test_weights_must_match_criteria(self, client):
        body = self.payload()
        body["weights"] = {"delta_v": 1.0}
        assert client.post("/api/scenarios", json=body).status_code == 422

    def test_empty_weights_become_equal_weights(self, client):
        body = self.payload("Equal weights")
        body["weights"] = {}
        response = client.post("/api/scenarios", json=body)
        assert response.status_code == 201
        weights = response.json()["weights"]
        assert pytest.approx(sum(weights.values()), abs=1e-9) == 1.0
        client.delete(f"/api/scenarios/{response.json()['uid']}")

    def test_run_uses_the_real_engine(self, client):
        if not _has_dataset(client):
            pytest.skip("no completed dataset snapshot")
        created = client.post("/api/scenarios", json=self.payload("Run me")).json()
        try:
            response = client.post(f"/api/scenarios/{created['uid']}/run")
            assert response.status_code == 200, response.text
            body = response.json()
            analysis_payload = body["analysis"]
            assert analysis_payload["kind"] == "ranking"
            assert analysis_payload["analysis_uid"]
            assert analysis_payload["summary"]["ranked"] > 0
            assert analysis_payload["candidates"]
            breakdown = analysis_payload["candidates"][0]["breakdown"]
            assert len(breakdown) == 3
            for entry in breakdown:
                assert entry["raw"] is not None
                assert 0.0 <= entry["normalized"] <= 1.0
                assert pytest.approx(entry["normalized"] * entry["weight"],
                                     abs=1e-5) == entry["contribution"]
            assert body["scenario"]["last_run_uid"] == analysis_payload["analysis_uid"]
            assert body["report"]["markdown"].endswith(".md")
        finally:
            client.delete(f"/api/scenarios/{created['uid']}")


class TestReports:
    def test_markdown_report_matches_the_run(self, client):
        if not _has_dataset(client):
            pytest.skip("no completed dataset snapshot")
        run = client.post("/api/analysis/rank", json={
            "criteria": ["delta_v", "duration", "diameter"],
            "weights": {"delta_v": 0.4, "duration": 0.3, "diameter": 0.3},
            "normalization": "minmax",
            "persist": True,
            "limit": 10,
        }).json()
        uid = run["analysis_uid"]
        assert uid

        listed = client.get("/api/reports").json()
        assert any(row["analysis_uid"] == uid for row in listed["reports"])

        markdown = client.get(f"/api/reports/{uid}.md")
        assert markdown.status_code == 200
        text = markdown.text
        assert "## 1. Objective" in text
        assert "## 7. Reproducibility" in text
        assert uid in text
        assert "0.4" in text  # the weight actually used
        assert run["top"][0]["des"] in text
        assert "not a mission design" in text

        payload = client.get(f"/api/reports/{uid}.json").json()
        assert payload["run"]["uid"] == uid
        assert payload["config"]["weights"]["delta_v"] == 0.4
        assert payload["dataset"]["uid"] == run["dataset"]["snapshot_uid"]

    def test_unknown_run_returns_404(self, client):
        assert client.get("/api/reports/not-a-run.md").status_code == 404
        assert client.get("/api/reports/not-a-run.json").status_code == 404
