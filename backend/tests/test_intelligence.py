"""KHAGOLANVESH Intelligence tests: grounded answers, real links, honest gaps."""
from __future__ import annotations

import pytest


def _has_catalog(client) -> bool:
    return bool(client.get("/api/catalog/status").json().get("has_catalog"))


def _ask(client, question: str, mode: str = "scientific"):
    return client.post("/api/intelligence/ask", json={"question": question, "mode": mode})


class TestMeta:
    def test_meta_declares_engine_and_limits(self, client):
        body = client.get("/api/intelligence/meta").json()
        assert body["name"] == "KHAGOLANVESH INTELLIGENCE"
        assert body["engine"] == "grounded-registry-v1"
        assert body["registries"]["concepts"] >= 30
        assert "does not use a generative language model" in body["limits"]
        assert len(body["suggested_questions"]) >= 6


class TestConcepts:
    def test_eccentricity_answer_has_formula_and_source(self, client):
        body = _ask(client, "What is eccentricity?").json()
        assert body["intent"] == "concept"
        assert any("q = a (1 - e)" in line for line in body["answer"])
        assert body["data"]["concept"] == "eccentricity"
        assert any("learn?concept=eccentricity" in c["href"] for c in body["citations"])

    def test_simple_mode_omits_the_formula(self, client):
        body = _ask(client, "What is eccentricity?", mode="simple").json()
        assert not any("q = a (1 - e)" in line for line in body["answer"])
        assert body["mode"] == "simple"

    def test_research_mode_includes_source(self, client):
        body = _ask(client, "What is eccentricity?", mode="research").json()
        assert any("JPL SBDB" in line for line in body["answer"])


class TestAsteroids:
    def test_eros_answer_uses_record_values(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = _ask(client, "Tell me about 433 Eros").json()
        assert body["intent"] == "asteroid"
        joined = " ".join(body["answer"])
        assert "0.2229" in joined
        assert "643" in joined
        assert body["data"]["object"] == "433"
        assert any("/learn?object=433" in c["href"] for c in body["citations"])

    def test_unknown_object_is_reported_not_invented(self, client):
        body = _ask(client, "Tell me about 999999").json()
        assert body["intent"] in {"asteroid", "asteroid-missing"}
        if body["intent"] == "asteroid-missing":
            assert "will not invent" in " ".join(body["answer"])


class TestGroundingRegressions:
    def test_formula_question_answers_the_formula_not_an_asteroid(self, client):
        body = _ask(client, "Explain the formula D = 1329 / sqrt(p) * 10^(-H/5)").json()
        assert body["intent"] == "formula"
        joined = " ".join(body["answer"])
        assert "1329" in joined and "p_V" in joined
        assert body["data"]["calculation_id"] == "physical.diameter_h_albedo"
        assert body["intent"] != "asteroid"

    def test_comparison_covers_both_objects(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = _ask(client, "Compare 433 Eros and 101955 Bennu").json()
        assert body["intent"] == "comparison"
        assert set(body["data"]["objects"]) == {"433", "101955"}
        assert len(body["data"]["objects"]) == 2
        joined = " ".join(body["answer"])
        assert "(433) Eros" in joined and "(101955) Bennu" in joined

    def test_partial_number_is_not_treated_as_an_object(self, client):
        body = _ask(client, "What is the diameter of asteroid Xyzzy 999?").json()
        assert body["intent"] == "asteroid-missing"
        assert body["data"]["found"] is False
        assert "No exact record for “999”" in " ".join(body["answer"])

    def test_dataset_count_question_reports_the_recorded_count(self, client):
        if not client.get("/api/data/status").json().get("has_data"):
            pytest.skip("NHATS dataset not loaded")
        body = _ask(client, "Did the NHATS dataset contain 7,228 eligible candidates?", mode="research").json()
        assert body["intent"] == "dataset"
        joined = " ".join(body["answer"])
        assert "7,228" in joined or "7228" in joined


class TestNavigationAndSearch:
    def test_navigation_returns_a_real_route(self, client):
        body = _ask(client, "Take me to the knowledge tree").json()
        assert body["intent"] == "navigation"
        assert body["citations"][0]["href"] == "/learn"

    def test_experiment_question_names_the_experiment(self, client):
        body = _ask(client, "Show me experiment E3").json()
        assert body["intent"] == "experiment"
        assert "Monte Carlo" in " ".join(body["answer"])

    def test_unknown_question_does_not_fabricate(self, client):
        body = _ask(client, "quantum flux capacitor of Ceres").json()
        assert body["total"] if "total" in body else True
        text = " ".join(body["answer"])
        assert "cannot find" in text or "matching records" in text
        assert all(c["href"].startswith("/") or c["href"].startswith("/api") for c in body["citations"])

    def test_short_question_is_rejected(self, client):
        response = client.post("/api/intelligence/ask", json={"question": "a", "mode": "scientific"})
        assert response.status_code == 422

    def test_disclaimer_is_attached(self, client):
        body = _ask(client, "Explain delta-v").json()
        assert body["engine"] == "grounded-registry-v1"
        assert "Grounded answer" in body["disclaimer"]
