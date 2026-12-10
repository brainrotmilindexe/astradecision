"""Phase V tests: concepts, the branching tree and unified search."""
from __future__ import annotations

import pytest


def _has_catalog(client) -> bool:
    return bool(client.get("/api/catalog/status").json().get("has_catalog"))


def _has_dataset(client) -> bool:
    return bool(client.get("/api/data/status").json().get("has_data"))


def _walk(node: dict, path: list[str] | None = None):
    path = (path or []) + [node["id"]]
    yield node, path
    for child in node.get("children") or []:
        yield from _walk(child, path)


class TestConcepts:
    def test_concepts_are_documented(self, client):
        body = client.get("/api/knowledge/concepts").json()
        assert body["count"] >= 30
        for concept in body["concepts"]:
            assert concept["term"] and concept["plain"] and concept["technical"]
            assert concept["source"] and concept["page"].startswith("/")
        ids = {c["id"] for c in body["concepts"]}
        assert {"eccentricity", "delta-v", "pareto", "monte-carlo", "checksum"} <= ids

    def test_formula_concepts_expose_their_equation(self, client):
        concept = client.get("/api/knowledge/concepts/eccentricity").json()
        assert "q = a (1 - e)" in concept["formula"]
        assert "dimensionless" in concept["technical"]

    def test_unknown_concept_is_404(self, client):
        assert client.get("/api/knowledge/concepts/nope").status_code == 404

    def test_page_registry_covers_the_workspace(self, client):
        pages = client.get("/api/knowledge/pages").json()
        hrefs = {page["href"] for page in pages["pages"]}
        assert {"/catalog", "/orbits", "/learn", "/research-studio", "/themes"} <= hrefs


class TestTree:
    def test_tree_has_all_six_branches(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/knowledge/tree/433").json()
        labels = [child["label"] for child in body["tree"]["children"]]
        assert labels == [
            "Identity", "Orbit", "Physical properties",
            "Mission accessibility", "Astredecision analysis", "Research evidence",
        ]

    def test_eccentricity_branch_has_value_formula_and_source(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/knowledge/tree/433").json()
        nodes = {node["id"]: node for node, _ in _walk(body["tree"])}
        eccentricity = next(n for n in nodes.values() if n["label"] == "Eccentricity")
        assert eccentricity["value"] == pytest.approx(0.2229)
        labels = [child["label"] for child in eccentricity["children"]]
        assert "What it means" in labels
        assert "Mathematical definition" in labels
        formula = next(c for c in eccentricity["children"]
                       if c["label"] == "Mathematical definition")
        assert "q = a (1 - e)" in formula["formula"]

    def test_tree_values_equal_the_computation_profile(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        profile = client.get("/api/compute/asteroid/433").json()
        tree = client.get("/api/knowledge/tree/433").json()
        period = next(i for s in profile["sections"] if s["key"] == "orbital"
                      for i in s["items"] if i["calculation_id"] == "orbital.period")
        nodes = {node["id"]: node for node, _ in _walk(tree["tree"])}
        period_node = next(n for n in nodes.values() if n["label"] == "Orbital period")
        assert period_node["value"] == period["value"]

    def test_nhats_tree_reaches_the_score(self, client):
        if not _has_dataset(client):
            pytest.skip("NHATS dataset not present")
        tree = client.get("/api/knowledge/tree/2010 JK1").json()
        nodes = {node["id"]: node for node, _ in _walk(tree["tree"])}
        score = next(n for n in nodes.values() if n["label"] == "Composite score")
        assert 0.0 <= score["value"] <= 1.0
        assert any("rank" in (note["summary"] or "") for note in score["children"])

    def test_unknown_asteroid_is_404(self, client):
        assert client.get("/api/knowledge/tree/NO-SUCH-OBJECT-123").status_code == 404


class TestSearch:
    def test_eccentricity_finds_concept_and_page(self, client):
        body = client.get("/api/knowledge/search", params={"q": "eccentricity"}).json()
        assert any(item["id"] == "eccentricity" for item in body["results"]["concepts"])
        assert body["total"] > 0

    def test_pareto_finds_concept_and_experiment_context(self, client):
        body = client.get("/api/knowledge/search", params={"q": "pareto"}).json()
        ids = {item["id"] for item in body["results"]["concepts"]}
        assert "pareto" in ids
        assert "e4" in ids or any("Pareto" in item["title"]
                                 for item in body["results"]["pages"])

    def test_search_returns_real_asteroid_destinations(self, client):
        if not _has_catalog(client):
            pytest.skip("catalogue not ingested")
        body = client.get("/api/knowledge/search", params={"q": "Eros"}).json()
        assert body["results"]["asteroids"]
        for hit in body["results"]["asteroids"]:
            assert hit["href"].startswith("/learn?object=")

    def test_calculation_search_finds_the_registry(self, client):
        body = client.get("/api/knowledge/search", params={"q": "perihelion"}).json()
        titles = {item["title"] for item in body["results"]["calculations"]}
        assert "Perihelion distance" in titles

    def test_short_query_is_rejected(self, client):
        assert client.get("/api/knowledge/search", params={"q": "a"}).status_code == 422
