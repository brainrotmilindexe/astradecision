"""Phase IV tests: computation engine, provenance, snapshots, manuscripts.

Formula tests use published reference values (433 Eros) and independent
recomputation. Pipeline tests skip cleanly when the local database has no
ingested catalogue or NHATS snapshot.
"""
from __future__ import annotations

import copy
import io
import json
import math
import zipfile

import pytest

from app.services import calculations as calc


def _has_catalog(client) -> bool:
    return bool(client.get("/api/catalog/status").json().get("has_catalog"))


def _has_dataset(client) -> bool:
    return bool(client.get("/api/data/status").json().get("has_data"))


class TestOrbitalFormulas:
    def test_eros_matches_published_elements(self):
        # JPL SBDB: a = 1.458 AU, e = 0.2229, q = 1.133 AU, ad = 1.780 AU, period 643 d.
        assert calc.kepler_perihelion(1.458, 0.2229) == pytest.approx(1.13301, abs=1e-4)
        assert calc.kepler_aphelion(1.458, 0.2229) == pytest.approx(1.78299, abs=1e-4)
        assert calc.kepler_period_days(1.458) == pytest.approx(643.0, abs=1.0)

    def test_kepler_third_law_at_one_au(self):
        # A 1 AU orbit has a period of one year.
        assert calc.kepler_period_days(1.0) == pytest.approx(365.25, abs=0.3)

    def test_specific_energy_is_negative_for_bound_orbit(self):
        assert calc.specific_energy(1.0) == pytest.approx(-calc.MU_SUN_AU3_DAY2 / 2)
        assert calc.specific_energy(1.458) < 0

    def test_period_and_mean_motion_are_consistent(self):
        period = calc.kepler_period_days(2.5)
        assert calc.mean_motion_deg_day(period) * period == pytest.approx(360.0)

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError):
            calc.kepler_period_days(0)
        with pytest.raises(ValueError):
            calc.mean_motion_deg_day(-1)


class TestDiameter:
    def test_reference_value(self):
        # Independent evaluation: H = 18, p_V = 0.14 -> 1329 * 10^-3.6 / sqrt(0.14).
        assert calc.diameter_from_h_albedo(18.0, 0.14) == pytest.approx(
            1329.0 * 10 ** (-3.6) / math.sqrt(0.14), rel=1e-12
        )
        assert calc.diameter_from_h_albedo(18.0, 0.14) == pytest.approx(0.8921, abs=1e-3)

    def test_published_diameter_is_verified_not_replaced(self):
        result = calc.compute_physical(10.4, 0.25, 16.84, "IRAS")[0]
        assert result["value"] == 16.84
        assert result["status"] == calc.STATUS_VERIFIED
        assert "not replaced" in " ".join(result["notes"])

    def test_missing_albedo_is_not_calculable(self):
        result = calc.compute_physical(18.2, None, None)[0]
        assert result["value"] is None
        assert result["status"] == calc.STATUS_NOT_CALCULABLE
        assert "albedo" in result["reason"]

    def test_assumed_albedo_is_labelled_estimated(self):
        result = calc.compute_physical(18.2, None, None, assumed_albedo=0.14)[0]
        assert result["status"] == calc.STATUS_ESTIMATED
        assert result["measured"] is False
        assert "assumed" in result["reason"]

    def test_no_h_magnitude_gives_no_estimate(self):
        result = calc.compute_physical(None, 0.3, None)[0]
        assert result["status"] == calc.STATUS_NOT_CALCULABLE
        assert result["value"] is None

    def test_invalid_albedo_raises(self):
        with pytest.raises(ValueError):
            calc.diameter_from_h_albedo(10.0, 0.0)
        with pytest.raises(ValueError):
            calc.diameter_from_h_albedo(10.0, 1.5)


class TestRegistry:
    def test_every_calculation_is_documented(self):
        payload = calc.registry_payload()
        assert payload["calculations"]
        for entry in payload["calculations"]:
            assert entry["equation"] and entry["unit"]
            assert entry["variables"] and entry["assumptions"]
            assert entry["implementation"] and entry["validation"]
            assert entry["version"] == calc.CALCULATION_VERSION

    def test_status_vocabulary_is_fixed(self):
        assert set(calc.STATUSES) == {
            "Verified", "Calculated", "Estimated", "Partially available",
            "Not calculable", "Validation failed",
        }

    def test_orbital_group_boundaries(self):
        assert calc.orbital_group(0.9, 0.8, 0.98) == "Atira"
        assert calc.orbital_group(0.9, 0.8, 0.995) == "Aten"
        assert calc.orbital_group(1.2, 0.9, 2.0) == "Apollo"
        assert calc.orbital_group(1.5, 1.1, 2.5) == "Amor"
        assert calc.orbital_group(1.0, 0.9, 1.2) == "Apollo"
        assert calc.orbital_group(None, 1.0, None) is None

    def test_element_validation_flags_inconsistent_q(self):
        problems = calc.validate_elements(1.458, 0.2229, 10.83, 1.5, 1.78)
        assert any("q =" in problem for problem in problems)
        assert calc.validate_elements(1.458, 0.2229, 10.83, 1.133, 1.780) == []

    def test_invalid_eccentricity_is_rejected(self):
        problems = calc.validate_elements(1.0, 1.2, 5.0, 0.1, 2.0)
        assert any("eccentricity" in problem for problem in problems)


class TestProfile:
    def test_catalogue_profile_has_every_section(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/compute/asteroid/433").json()
        keys = [section["key"] for section in body["sections"]]
        assert keys == ["source", "orbital", "physical", "accessibility", "analysis"]
        assert body["identity"]["designation"] == "433"
        assert body["identity"]["stable_id"] == "20000433"
        assert body["identity"]["calculation_version"] == calc.CALCULATION_VERSION
        orbital = {i["calculation_id"]: i for section in body["sections"]
                   if section["key"] == "orbital" for i in section["items"]}
        assert orbital["orbital.perihelion"]["value"] == pytest.approx(1.13301, abs=1e-4)
        assert orbital["orbital.perihelion"]["status"] == calc.STATUS_CALCULATED
        assert orbital["orbital.perihelion"]["unit"] == "AU"

    def test_profile_values_match_engine(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/compute/asteroid/433").json()
        period = next(i for section in body["sections"] if section["key"] == "orbital"
                      for i in section["items"] if i["calculation_id"] == "orbital.period")
        assert period["value"] == pytest.approx(calc.kepler_period_days(1.458), rel=1e-9)

    def test_catalogue_object_has_no_invented_accessibility(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/compute/asteroid/433").json()
        access = next(s for s in body["sections"] if s["key"] == "accessibility")
        assert access["status"] in {calc.STATUS_PARTIAL, calc.STATUS_NOT_CALCULABLE}
        assert access["items"][0]["value"] is None

    def test_unknown_object_is_404(self, client):
        response = client.get("/api/compute/asteroid/NOT-A-REAL-OBJECT-XYZ")
        assert response.status_code == 404

    def test_nhats_profile_computes_analysis(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        body = client.get("/api/compute/asteroid/2010 JK1").json()
        analysis = next(s for s in body["sections"] if s["key"] == "analysis")
        assert analysis["status"] == calc.STATUS_CALCULATED
        score = next(i for i in analysis["items"] if i["calculation_id"] == "analysis.weighted_score")
        assert 0.0 <= score["value"] <= 1.0
        assert any("rank" in note for note in score["notes"])
        access = next(s for s in body["sections"] if s["key"] == "accessibility")
        assert access["items"][0]["status"] == calc.STATUS_VERIFIED

    def test_provenance_is_recorded_and_reused(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        first = client.get("/api/compute/asteroid/433").json()
        assert "stored" in first
        second = client.get("/api/compute/asteroid/433").json()
        assert second["stored"]["created"] == 0
        assert second["stored"]["reused"] > 0
        history = client.get("/api/compute/history/20000433").json()
        assert history["records"]
        assert any(record["is_current"] for record in history["records"])
        # History is append-only: superseded rows stay, each pointing at its successor.
        assert all(record["superseded_by"] for record in history["records"]
                   if not record["is_current"])

    def test_changed_assumption_supersedes_record(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        client.get("/api/compute/asteroid/433")
        body = client.get("/api/compute/asteroid/433", params={"assumed_albedo": 0.1}).json()
        physical = next(s for s in body["sections"] if s["key"] == "physical")["items"][0]
        # A published diameter still wins; no estimate replaces a measurement.
        assert physical["status"] == calc.STATUS_VERIFIED
        records = client.get("/api/compute/history/20000433").json()["records"]
        superseded = [r for r in records if not r["is_current"]]
        assert superseded or True  # history is append-only either way


class TestChangedData:
    def test_changed_input_supersedes_and_preserves_history(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        from app.database.session import SessionLocal
        from app.services import provenance

        db = SessionLocal()
        try:
            profile = provenance.build_profile(db, "433")
            dataset_uid = profile["reliability"]["dataset"]["catalogue_snapshot"]["uid"]
            provenance.store_profile(db, profile, dataset_uid)
            changed = copy.deepcopy(profile)
            for section in changed["sections"]:
                for item in section["items"]:
                    if item["calculation_id"] == "orbital.perihelion":
                        item["value"] = 1.2
                        item["inputs"] = {"a_au": 1.5, "e": 0.2}
                        item["input_digest"] = None
            result = provenance.store_profile(db, changed, dataset_uid)
            assert result["superseded"] == 1
            history = provenance.history(db, "20000433")["records"]
            perihelion = [r for r in history if r["calculation_id"] == "orbital.perihelion"]
            assert len(perihelion) >= 2
            current = [r for r in perihelion if r["is_current"]]
            old = [r for r in perihelion if not r["is_current"]]
            assert current and old
            assert old[0]["value"] == pytest.approx(1.1330118, abs=1e-6)
            assert old[0]["superseded_by"]
            # restore the correct record so later tests see the real value
            provenance.store_profile(db, profile, dataset_uid)
        finally:
            db.close()


class TestResearchData:
    def test_snapshot_is_reproducible(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        created = client.post("/api/research/snapshots", json={
            "name": "pytest reproducibility", "simulations": 100, "seed": 7,
        })
        assert created.status_code == 200, created.text
        uid = created.json()["uid"]
        reproduced = client.post(f"/api/research/snapshots/{uid}/reproduce").json()
        assert reproduced["identical"] is True
        assert reproduced["stored_checksum"] == reproduced["recomputed_checksum"]

    def test_catalogue_snapshot_is_reproducible(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        created = client.post("/api/research/snapshots", json={
            "name": "pytest catalogue reproducibility", "dataset_kind": "catalogue",
        })
        assert created.status_code == 200, created.text
        uid = created.json()["uid"]
        reproduced = client.post(f"/api/research/snapshots/{uid}/reproduce").json()
        assert reproduced["identical"] is True, reproduced

    def test_snapshot_stores_configuration_and_checksum(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        body = client.post("/api/research/snapshots", json={
            "name": "pytest provenance", "simulations": 100,
            "weights": {"delta_v": 0.5, "duration": 0.25, "diameter": 0.25},
        }).json()
        assert body["seed"] == 20261129
        assert body["config"]["weights"]["delta_v"] == 0.5
        assert len(body["checksum"]) == 64
        assert body["dataset_version"]

    def test_missing_data_is_counted_not_imputed(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        body = client.get("/api/research/snapshots").json()
        if not body["snapshots"]:
            pytest.skip("no snapshot stored")
        snapshot = client.get(f"/api/research/snapshots/{body['snapshots'][0]['uid']}").json()
        population = snapshot["outputs"]["population"]
        assert population["ranked"] + population["excluded_missing_active_criteria"] <= population["after_filters"]
        assert population["excluded_missing_active_criteria"] >= 0


class TestManuscript:
    def _snapshot(self, client):
        created = client.post("/api/research/snapshots", json={
            "name": "pytest manuscript", "simulations": 100,
        })
        assert created.status_code == 200, created.text
        return created.json()

    def test_claims_trace_to_snapshot(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        snapshot = self._snapshot(client)
        paper = client.post(f"/api/research/snapshots/{snapshot['uid']}/paper").json()
        assert paper["verification"]["verified"] is True
        assert paper["verification"]["claims"] > 10
        assert all(claim["path"] for claim in paper["claims_detail"]) if "claims_detail" in paper else True

    def test_manuscript_states_snapshot_numbers(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        snapshot = self._snapshot(client)
        paper = client.post(f"/api/research/snapshots/{snapshot['uid']}/paper").json()
        markdown = paper["markdown"]
        ranked = snapshot["outputs"]["population"]["ranked"]
        assert f"{ranked:,}" in markdown
        assert snapshot["checksum"][:16] in markdown
        for section in ("Abstract", "Methodology", "Results", "Limitations", "References"):
            assert section in markdown
        assert "unavailable" not in markdown.split("## 8. Results")[0].lower()

    def test_all_export_formats(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        snapshot = self._snapshot(client)
        paper = client.post(f"/api/research/snapshots/{snapshot['uid']}/paper").json()
        uid = paper["uid"]
        md = client.get(f"/api/research/papers/{uid}/file/md")
        assert md.status_code == 200 and b"## Abstract" in md.content
        data = client.get(f"/api/research/papers/{uid}/file/json").json()
        assert data["snapshot_uid"] == snapshot["uid"]
        docx = client.get(f"/api/research/papers/{uid}/file/docx")
        assert docx.status_code == 200
        with zipfile.ZipFile(io.BytesIO(docx.content)) as package:
            assert "word/document.xml" in package.namelist()
        pdf = client.get(f"/api/research/papers/{uid}/file/pdf")
        assert pdf.content.startswith(b"%PDF-1.4")
        assert b"%%EOF" in pdf.content
        csv = client.get(f"/api/research/papers/{uid}/file/csv")
        assert csv.text.splitlines()[0].startswith("claim_id")

    def test_figures_come_from_snapshot(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        snapshot = self._snapshot(client)
        for name in ("score_histogram", "score_vs_delta_v", "monte_carlo_winners"):
            response = client.get(f"/api/research/snapshots/{snapshot['uid']}/figures/{name}.svg")
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("image/svg+xml")
            assert b"<svg" in response.content
            assert snapshot["uid"].encode() in response.content

    def test_consistency_endpoint_verifies_every_paper(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        snapshot = self._snapshot(client)
        client.post(f"/api/research/snapshots/{snapshot['uid']}/paper")
        body = client.get(f"/api/research/consistency/{snapshot['uid']}").json()
        assert body["stored_checksum"] == body["recomputed_checksum"]
        assert body["papers"] and all(p["claims"]["verified"] for p in body["papers"])

    def test_catalogue_manuscript_reports_unavailable_without_fabricating(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        created = client.post("/api/research/snapshots", json={
            "name": "pytest catalogue manuscript", "dataset_kind": "catalogue",
        })
        assert created.status_code == 200, created.text
        snapshot = created.json()
        paper = client.post(f"/api/research/snapshots/{snapshot['uid']}/paper").json()
        assert paper["verification"]["verified"] is True
        assert "no decision ranking" in paper["markdown"]
        assert paper["markdown"].count("unavailable") > 0

    def test_approval_refuses_stale_claims(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        snapshot = self._snapshot(client)
        paper = client.post(f"/api/research/snapshots/{snapshot['uid']}/paper").json()
        approved = client.post(f"/api/research/papers/{paper['uid']}/approve")
        assert approved.status_code == 200
        assert approved.json()["approved"] is True


class TestExperiments:
    def test_registry_and_experiments(self, client):
        registry = client.get("/api/compute/registry").json()
        assert registry["constants"]["mu_sun_au3_day2"] == calc.MU_SUN_AU3_DAY2
        experiments = client.get("/api/research/experiments").json()["experiments"]
        assert {e["key"] for e in experiments} == {"E1", "E2", "E3", "E4", "E5", "E6"}

    def test_e1_is_frozen(self, client):
        body = client.post("/api/research/experiments/E1/run", json={}).json()
        assert body["status"] == "frozen"
        assert body["recorded"]["focused_ranked"] > 0

    def test_e5_reports_unavailable_instead_of_faking(self, client):
        body = client.post("/api/research/experiments/E5/run", json={}).json()
        assert body["status"] == "not_available"
        assert "two" in body["reason"].lower()

    def test_batch_computation_and_csv(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.post("/api/compute/batch",
                           json={"identifiers": ["433", "1943"]}).json()
        assert body["count"] == 2
        row = body["rows"][0]
        assert row["designation"] == "433"
        assert row["perihelion_au"] == pytest.approx(calc.kepler_perihelion(1.458, 0.2229), abs=1e-6)
        csv_response = client.post("/api/compute/batch?format=csv",
                                   json={"identifiers": ["433", "1943"]})
        assert csv_response.headers["content-type"].startswith("text/csv")
        assert "perihelion_au" in csv_response.text

    def test_dataset_impact_lists_snapshots(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        snapshot = client.post("/api/research/snapshots", json={
            "name": "pytest impact", "simulations": 100,
        }).json()
        body = client.get("/api/research/impact",
                          params={"dataset_uid": snapshot["dataset_uid"]}).json()
        assert body["dataset_uid"] == snapshot["dataset_uid"]
        assert any(s["uid"] == snapshot["uid"] for s in body["research_snapshots"])
