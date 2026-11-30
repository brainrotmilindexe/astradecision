"""Unit tests for parsing, unit conversion, diameter resolution and matching."""
from __future__ import annotations

import math

import pytest

from app.services import cleaning, units


class TestParsing:
    def test_to_float_handles_jpl_formats(self):
        assert cleaning.to_float("3.e3") == 3000.0
        assert cleaning.to_float(" 12.5 ") == 12.5
        assert cleaning.to_float(None) is None
        assert cleaning.to_float("") is None
        assert cleaning.to_float("n/a") is None
        assert cleaning.to_float(float("inf")) is None

    def test_to_int(self):
        assert cleaning.to_int("8") == 8
        assert cleaning.to_int(None) is None

    def test_canonical_designation(self):
        assert cleaning.canonical_designation("  2000 sg344 ") == "2000 SG344"
        assert cleaning.canonical_designation("099942") == "99942"
        assert cleaning.canonical_designation("(433)") == "433"

    def test_designation_keys(self):
        keys = cleaning.designation_keys("2000 SG344", "       (2000 SG344)")
        assert "2000 SG344" in keys
        keys = cleaning.designation_keys("433", "   433 Eros (A898 PA)")
        assert "433" in keys


class TestUnits:
    def test_metres_to_km(self):
        assert units.metres_to_km(1000) == 1.0
        assert units.metres_to_km(None) is None
        assert units.metres_to_km(20) == pytest.approx(0.02)

    def test_days_to_years(self):
        assert units.days_to_years(365.25) == pytest.approx(1.0)

    def test_round_trip_days(self):
        assert units.round_trip_days(10, 5, 12) == 27
        assert units.round_trip_days(10, None, 12) is None


class TestDiameter:
    def test_formula_matches_apophis(self):
        # H = 19.09, p = 0.35 -> D ~ 0.3415 km (published value 0.34 km)
        d = cleaning.estimate_diameter_km(19.09, 0.35)
        assert d == pytest.approx(1329 / math.sqrt(0.35) * 10 ** (-19.09 / 5), rel=1e-12)
        assert d == pytest.approx(0.3415, abs=5e-4)

    def test_missing_albedo_never_assumed(self):
        assert cleaning.estimate_diameter_km(19.09, None) is None
        assert cleaning.estimate_diameter_km(None, 0.35) is None
        assert cleaning.estimate_diameter_km(19.09, 0.0) is None

    def test_uncertainty_propagation(self):
        d = cleaning.estimate_diameter_km(19.09, 0.35)
        sigma = cleaning.estimate_diameter_sigma_km(d, 0.19, 0.35, 0.10)
        # Both terms known analytically.
        expected = math.sqrt((math.log(10) / 5 * d * 0.19) ** 2 + (d * 0.10 / (2 * 0.35)) ** 2)
        assert sigma == pytest.approx(expected)

    def test_sigma_unavailable_without_inputs(self):
        assert cleaning.estimate_diameter_sigma_km(1.0, None, None, None) is None

    def test_published_diameter_preferred(self):
        result = cleaning.resolve_diameter(
            {"H": "19.09", "albedo": "0.35", "diameter": "0.34"},
            {"min_size": "200", "max_size": "400"},
        )
        assert result["diameter_km"] == 0.34
        assert result["diameter_source"] == "sbdb_published"

    def test_h_albedo_estimate_second(self):
        result = cleaning.resolve_diameter(
            {"H": "19.09", "albedo": "0.35", "diameter": None},
            {"min_size": "200", "max_size": "400"},
        )
        assert result["diameter_source"] == "estimated_h_albedo"
        assert result["diameter_km"] == pytest.approx(0.3415, abs=5e-4)

    def test_nhats_range_midpoint_last_resort(self):
        result = cleaning.resolve_diameter(
            {"H": "24.4", "albedo": None, "diameter": None},
            {"min_size": "23", "max_size": "103"},
        )
        assert result["diameter_source"] == "nhats_size_range_midpoint"
        assert result["diameter_km"] == pytest.approx((0.023 + 0.103) / 2)
        assert result["diameter_sigma_km"] == pytest.approx((0.103 - 0.023) / 2)

    def test_no_inputs_returns_unavailable(self):
        result = cleaning.resolve_diameter({}, {})
        assert result["diameter_km"] is None
        assert result["diameter_source"] is None


class TestCandidateBuilding:
    def nhats_row(self, **overrides):
        row = {
            "des": "2010 JK1",
            "fullname": "       (2010 JK1)",
            "h": "24.4",
            "min_size": "23",
            "max_size": "103",
            "occ": "2",
            "min_dv": {"dv": "5.570", "dur": 314},
            "min_dur": {"dv": "6.100", "dur": 280},
            "n_via_traj": 776043,
            "obs_start": "2033-03-30",
            "obs_end": "2033-06-06",
            "obs_mag": "22.87",
            "obs_flag": " ",
            "orbit_id": "25",
            "radar_obs_a": None,
            "radar_snr_a": None,
            "radar_obs_g": None,
            "radar_snr_g": None,
        }
        row.update(overrides)
        return row

    def test_unit_conversion_is_explicit(self):
        candidate = cleaning.build_candidate(self.nhats_row(), None)
        assert candidate["diameter_min_km"] == pytest.approx(0.023)
        assert candidate["diameter_max_km"] == pytest.approx(0.103)
        assert candidate["min_dv_km_s"] == pytest.approx(5.57)
        assert candidate["min_dv_duration_days"] == 314
        assert candidate["occ"] == 2

    def test_opportunities_are_kept_separate(self):
        candidate = cleaning.build_candidate(self.nhats_row(), None)
        # min-dv opportunity duration must stay paired with the min-dv value.
        assert candidate["min_dv_km_s"] == 5.57
        assert candidate["min_dv_duration_days"] == 314
        assert candidate["min_duration_days"] == 280
        assert candidate["min_duration_dv_km_s"] == 6.1

    def test_missing_diameter_is_excluded_not_zeroed(self):
        candidate = cleaning.build_candidate(self.nhats_row(min_size=None, max_size=None), None)
        assert candidate["diameter_km"] is None
        assert candidate["exclusion_reason"].startswith("missing core criterion")
        assert "diameter_km" in candidate["missing_fields"]

    def test_out_of_range_values_cleared(self):
        candidate = cleaning.build_candidate(self.nhats_row(occ="42"), None)
        assert candidate["occ"] is None
        assert any(flag.startswith("invalid_range:occ") for flag in candidate["quality_flags"])

    def test_completeness(self):
        candidate = cleaning.build_candidate(self.nhats_row(), None)
        assert 0.0 <= candidate["completeness"] <= 1.0
        assert "albedo" in candidate["missing_fields"]


class TestMatching:
    def test_match_build_and_duplicate_detection(self):
        nhats_rows = [
            {"des": "433", "fullname": "433 Eros", "min_dv": {"dv": "5.0", "dur": 300},
             "min_dur": {"dv": "6.0", "dur": 250}, "occ": "0", "min_size": "16840",
             "max_size": "16840", "h": "10.4"},
            {"des": "433", "fullname": "433 Eros duplicate", "min_dv": {"dv": "5.0", "dur": 300},
             "min_dur": {"dv": "6.0", "dur": 250}, "occ": "0", "min_size": "16840",
             "max_size": "16840", "h": "10.4"},
        ]
        sbdb_rows = [{"pdes": "433", "full_name": "   433 Eros (A898 PA)", "H": "10.40",
                      "diameter": "16.84", "albedo": "0.25", "condition_code": "0",
                      "spkid": 20000433, "class": "AMO"}]
        result = cleaning.match_and_build(nhats_rows, sbdb_rows)
        assert len(result["candidates"]) == 1
        validation = result["validation"]
        assert validation["duplicates_removed"] == 1
        assert validation["matched_records"] == 1
        assert validation["match_rate"] == 1.0
        assert result["candidates"][0]["diameter_source"] == "sbdb_published"

    def test_occ_disagreement_flagged(self):
        nhats_rows = [{"des": "433", "fullname": "433 Eros", "min_dv": {"dv": "5.0", "dur": 300},
                       "min_dur": {"dv": "6.0", "dur": 250}, "occ": "6", "min_size": "16840",
                       "max_size": "16840", "h": "10.4"}]
        sbdb_rows = [{"pdes": "433", "full_name": "   433 Eros", "H": "10.40",
                      "diameter": "16.84", "albedo": "0.25", "condition_code": "0",
                      "spkid": 20000433, "class": "AMO"}]
        result = cleaning.match_and_build(nhats_rows, sbdb_rows)
        assert any(flag.startswith("occ_source_disagreement") for flag in
                   result["candidates"][0]["quality_flags"])
