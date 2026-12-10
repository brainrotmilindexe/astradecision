"""KHAGOLANVESH Intelligence: a grounded scientific guide.

This assistant is deterministic and evidence-linked. It answers from the live
catalogue, the computation profile, the calculation registry and the concept
registry. It does not generate free-form text from a language model, so it
cannot invent a value, a citation or an experiment result.

Every answer carries the records it used and links that open the real page.
When the platform cannot answer, it says so and points to the closest tool.
"""
from __future__ import annotations

import re
from urllib.parse import quote

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import Asteroid, NeoObject, Snapshot
from app.services import analysis, knowledge, neo_catalog, provenance
from app.services import calculations as calc

ENGINE = "grounded-registry-v1"
MODES = ("simple", "scientific", "research")

PAGE_LINKS = {
    "catalog": {"label": "NEO catalogue", "href": "/catalog"},
    "orbits": {"label": "Orbit workspace", "href": "/orbits"},
    "learn": {"label": "Knowledge tree", "href": "/learn"},
    "search": {"label": "Unified search", "href": "/search"},
    "leaderboard": {"label": "Mission leaderboard", "href": "/mission-lab"},
    "pareto": {"label": "Pareto explorer", "href": "/trade-offs"},
    "robustness": {"label": "Robustness lab", "href": "/robustness"},
    "research": {"label": "Research studio", "href": "/research-studio"},
    "downloads": {"label": "Download centre", "href": "/downloads"},
    "glossary": {"label": "Glossary", "href": "/glossary"},
    "themes": {"label": "Theme gallery", "href": "/themes"},
    "methodology": {"label": "Methodology", "href": "/methodology"},
    "audit": {"label": "Data and audit", "href": "/data-audit"},
    "catalog_object": {"label": "Asteroid record", "href": "/catalog"},
}

EXPERIMENTS = {
    "e1": ("E1 — accessibility constraints", "The recorded comparison of a focused and a broader NHATS acquisition with fixed criteria and weights."),
    "e2": ("E2 — weight sensitivity", "One-at-a-time weight sweeps with rank correlation and top-k overlap against the baseline."),
    "e3": ("E3 — Monte Carlo robustness", "Seeded Dirichlet weight draws over the fixed population. Frequencies describe preference sensitivity, not physical probability."),
    "e4": ("E4 — Pareto trade-offs", "The non-dominated frontier in the direction-corrected criterion space."),
    "e5": ("E5 — candidate population sensitivity", "Requires two complete acquisitions. The platform stores one active NHATS snapshot, so E5 reports itself unavailable."),
    "e6": ("E6 — alternative ranking methods", "Single-criterion and equal-weight rankings compared by Spearman rho and top-k overlap."),
}


def _concept_link(concept_id: str) -> dict:
    return {"label": "Open the full explanation", "href": f"/learn?concept={concept_id}", "kind": "concept"}


def _find_concept(question: str) -> dict | None:
    text = question.lower()
    best = None
    best_score = 0
    for concept in knowledge.CONCEPTS:
        names = [concept["term"].lower(), concept["id"].replace("-", " ")]
        names += [alias.lower() for alias in concept.get("aliases") or []]
        for name in names:
            if len(name) < 3:
                continue
            if re.search(rf"\b{re.escape(name)}\b", text):
                score = len(name.split())
                if score > best_score:
                    best, best_score = concept, score
    return best


def _looks_like_formula(question: str) -> bool:
    text = question.lower()
    return any(mark in text for mark in ("formula", "equation", "sqrt", "^", "*", " / ")) or "=" in text


def _designation(question: str) -> str | None:
    match = re.search(r"\b(?:19|20)\d{2}\s?[A-Z]{1,2}\d{0,3}\b", question)
    return match.group(0) if match else None


def _asteroid_identifier(question: str) -> str | None:
    designation = _designation(question)
    if designation:
        return designation
    if _looks_like_formula(question):
        return None
    # A bare integer is only an object hint when it is a standalone token, not a
    # quantity inside a longer number, range or comma-separated count.
    match = re.search(r"(?<![\d,.])(\d{3,7})(?![\d,.%])", question)
    return match.group(1) if match else None


def _exact_object(db: Session, identifier: str) -> bool:
    """True only for an exact catalogue match, never a substring or fuzzy hit."""
    text = (identifier or "").strip()
    if not text:
        return False
    catalogue = neo_catalog.latest_catalog(db)
    if catalogue is not None:
        hit = (
            db.query(NeoObject)
            .filter(NeoObject.catalog_id == catalogue.id)
            .filter(or_(
                NeoObject.spkid == text,
                NeoObject.pdes == text,
                NeoObject.pdes == text.lstrip("0"),
                NeoObject.name == text,
                NeoObject.full_name == text,
            ))
            .first()
        )
        if hit is not None:
            return True
    snapshot = analysis.latest_snapshot(db)
    if snapshot is not None:
        hit = (
            db.query(Asteroid)
            .filter(Asteroid.snapshot_id == snapshot.id)
            .filter(Asteroid.des == text)
            .first()
        )
        if hit is not None:
            return True
    return False


def _named_object(db: Session, question: str) -> str | None:
    """Match a capitalised proper name such as Apophis against catalogue names."""
    catalogue = neo_catalog.latest_catalog(db)
    if catalogue is None:
        return None
    words = re.findall(r"\b[A-Z][a-z]{2,}\b", question)
    for word in words:
        if word.lower() in {"tell", "what", "when", "where", "which", "how", "explain", "compare", "open", "show", "please", "asteroid"}:
            continue
        hit = (
            db.query(NeoObject)
            .filter(NeoObject.catalog_id == catalogue.id)
            .filter(or_(NeoObject.name == word, NeoObject.name == word.upper(), NeoObject.name == word.lower()))
            .first()
        )
        if hit is not None:
            return hit.name or hit.pdes
    return None


def _comparison_identifiers(db: Session, question: str) -> list[str]:
    found: list[str] = []
    for token in re.findall(r"\b(?:19|20)\d{2}\s?[A-Z]{1,2}\d{0,3}\b|(?<![\d,.])\d{3,7}(?![\d,.%])", question):
        token = token.strip()
        if token not in found and _exact_object(db, token):
            found.append(token)
    named = _named_object(db, question)
    if named and named not in found:
        found.append(named)
    return found


def _formula_spec(question: str) -> calc.CalculationSpec | None:
    compact = re.sub(r"\s+", "", question.lower())
    for spec in calc.REGISTRY.values():
        equation = re.sub(r"\s+", "", spec.equation.lower())
        if equation and equation in compact:
            return spec
    if "1329" in compact and ("diameter" in compact or "albedo" in compact or "h/5" in compact):
        return calc.REGISTRY.get("physical.diameter_h_albedo")
    if "formula" not in question.lower() and "equation" not in question.lower():
        return None
    words = question.lower()
    for spec in calc.REGISTRY.values():
        if any(word in words for word in spec.id.split(".")):
            return spec
        if spec.name.lower() in words:
            return spec
    return None


def _formula_answer(spec: calc.CalculationSpec, mode: str) -> dict:
    body = [f"{spec.name}.", f"Formula: {spec.equation}"]
    body += [f"Variable: {variable}" for variable in spec.variables]
    body.append(f"Unit: {spec.unit}. Category: {spec.category}.")
    if mode != "simple":
        body += [f"Assumption: {assumption}" for assumption in spec.assumptions]
        body.append("Implementation: " + spec.implementation)
        body.append("Validation: " + spec.validation)
    if mode == "research":
        body.append(f"Calculation version: {spec.version}.")
    return {
        "answer": body,
        "citations": [
            {"label": "Calculation registry", "href": "/api/compute/registry", "kind": "api"},
            {"label": "Methodology", "href": "/methodology"},
            {"label": "Open the full explanation", "href": "/learn?concept=" + spec.id, "kind": "concept"},
        ],
        "data": {"calculation_id": spec.id, "formula": spec.equation, "version": spec.version},
    }


def _comparison_answer(db: Session, identifiers: list[str], mode: str) -> dict:
    answers = []
    citations = []
    objects = []
    for identifier in identifiers[:4]:
        result = _asteroid_answer(db, identifier, mode)
        if result is None:
            continue
        designation = result["data"]["object"]
        if designation in objects:
            continue
        answers.append((designation, result["answer"]))
        citations.extend(result["citations"][:2])
        objects.append(designation)
    if len(answers) < 2:
        return {
            "answer": [
                "A comparison needs at least two exact catalogue objects.",
                "Give two exact designations or SPK-IDs, for example: compare 433 and 101955.",
            ],
            "citations": [PAGE_LINKS["catalog"], {"label": "Candidate comparison", "href": "/compare"}],
            "data": {"objects": objects, "found": False},
        }
    paragraphs = []
    for name, lines in answers:
        paragraphs.append(f"{name}:")
        paragraphs.extend("  " + line for line in lines)
    paragraphs.append("The comparison uses the same stored records as each profile. It does not rank the objects against each other; use the comparison workspace for a full side-by-side table.")
    citations.append({"label": "Candidate comparison", "href": "/compare", "kind": "page"})
    return {"answer": paragraphs, "citations": citations, "data": {"objects": objects, "found": True}}


def _dataset_line(db: Session) -> tuple[str, list[dict], dict]:
    snapshot = analysis.latest_snapshot(db)
    if snapshot is None:
        return (
            "No verified NHATS dataset snapshot is loaded in this deployment, so mission-accessibility and ranking answers are unavailable. The SBDB catalogue is still available.",
            [PAGE_LINKS["research"], PAGE_LINKS["audit"]],
            {"dataset": None},
        )
    meta = analysis.dataset_meta(db, snapshot)
    counted = meta.get("eligible_count")
    line = (
        f"The active dataset snapshot is {snapshot.uid} with "
        f"{counted if counted is not None else 'an unknown number of'} eligible candidates."
    )
    return line, [PAGE_LINKS["leaderboard"], PAGE_LINKS["audit"]], {"dataset": snapshot.uid, "counts": {key: meta.get(key) for key in ("nhats_count", "matched_count", "eligible_count", "excluded_count")}}


def _asteroid_answer(db: Session, identifier: str, mode: str) -> dict | None:
    try:
        payload = knowledge.build_tree(db, identifier)
    except (LookupError, ValueError):
        return None
    tree = payload["tree"]
    identity = payload["identity"]

    def matching(label: str) -> list[dict]:
        """Find a branch label, including qualified labels such as
        'Diameter (published)' or 'Diameter from H and albedo'."""
        wanted = label.lower()
        found: list[dict] = []
        stack = [tree]
        while stack:
            node = stack.pop()
            if node["label"].lower() == wanted or node["label"].lower().startswith(wanted + " "):
                found.append(node)
            stack.extend(node.get("children") or [])
        return found

    def line(label: str) -> str:
        candidates = matching(label)
        if not candidates:
            return f"{label}: not available in the record."
        # Prefer a branch that carries a value; a published value wins over a
        # derived one only when both exist and both are non-empty.
        with_value = [n for n in candidates if n["value"] not in (None, "")]
        node = (with_value or candidates)[0]
        if node["value"] in (None, ""):
            return f"{label}: {node['summary']}"
        unit = f" {node['unit']}" if node.get("unit") else ""
        status = f" ({node['status']})" if node.get("status") else ""
        qualified = "" if node["label"].lower() == label.lower() else f" [{node['label']}]"
        return f"{label}{qualified}: {node['value']}{unit}{status}"

    paragraphs = [
        f"{identity.get('full_name') or identity['designation']} is classified as "
        f"{identity.get('classification') or 'an unclassified near-Earth object'}.",
        line("Eccentricity"),
        line("Perihelion distance"),
        line("Orbital period"),
        line("Diameter"),
        line("Minimum delta-v"),
        line("Mission duration"),
    ]
    if mode == "simple":
        paragraphs = [
            f"{identity.get('full_name') or identity['designation']} is an asteroid in the catalogue.",
            "Its orbit is described by its size, its shape (eccentricity) and its tilt.",
            "Mission accessibility is separate: it needs a real trajectory study and is not derived from the orbit.",
        ]
    elif mode == "research":
        paragraphs.append(
            "Calculation version: " + identity["calculation_version"]
            + ". Input digest: " + payload["input_digest"][:16]
            + ". Source: " + ", ".join(identity.get("domains") or ["recorded dataset"]) + "."
        )
    return {
        "answer": paragraphs,
        "citations": [
            {"label": f"Knowledge tree for {identity['designation']}", "href": f"/learn?object={identity['designation'].replace(' ', '_')}", "kind": "tree"},
            {"label": "Full computation profile", "href": "/api/compute/asteroid/" + quote(identity["designation"], safe=""), "kind": "api"},
            PAGE_LINKS["methodology"],
        ],
        "data": {
            "object": identity["designation"],
            "classification": identity.get("classification"),
            "calculation_version": identity["calculation_version"],
            "input_digest": payload["input_digest"],
        },
    }


def _ranking_answer(db: Session, mode: str) -> dict:
    line, links, data = _dataset_line(db)
    paragraphs = [
        line,
        "A score is a weighted sum of direction-corrected normalised criteria. It orders candidates inside one population; it is not mission feasibility.",
    ]
    if mode != "simple":
        paragraphs.append(
            "Delta-v and duration come from NASA/JPL NHATS trajectory opportunities. The minimum-delta-v and minimum-duration records are separate and are never combined."
        )
    if mode == "research":
        paragraphs.append(
            "Reproduce a ranking from the snapshot, weights, normalisation and seed recorded in the research snapshot. The checksum must match."
        )
    return {"answer": paragraphs, "citations": links + [PAGE_LINKS["research"]], "data": data}


def _experiment_answer(code: str, mode: str) -> dict:
    name, description = EXPERIMENTS[code]
    paragraphs = [f"{name}.", description]
    if mode == "research":
        paragraphs.append(
            "Open the research studio to inspect the recorded experiment configuration, outputs and validation status. Absent evidence is reported as absent, not filled in."
        )
    return {
        "answer": paragraphs,
        "citations": [PAGE_LINKS["research"], {"label": f"Explanation of {code.upper()}", "href": f"/learn?concept={code}", "kind": "concept"}],
        "data": {"experiment": code.upper()},
    }


def _navigation_answer(question: str) -> dict | None:
    text = question.lower()
    routes = [
        (("knowledge tree", "tree", "branch"), PAGE_LINKS["learn"]),
        (("glossary", "definition", "term"), PAGE_LINKS["glossary"]),
        (("download", "export", "csv", "citation", "bibtex"), PAGE_LINKS["downloads"]),
        (("theme", "appearance", "colour", "color"), PAGE_LINKS["themes"]),
        (("pareto", "trade-off", "tradeoff"), PAGE_LINKS["pareto"]),
        (("monte carlo", "robust", "uncertainty"), PAGE_LINKS["robustness"]),
        (("snapshot", "reproduce", "paper", "manuscript"), PAGE_LINKS["research"]),
        (("catalogue", "catalog", "asteroid list"), PAGE_LINKS["catalog"]),
        (("orbit",), PAGE_LINKS["orbits"]),
        (("leaderboard", "ranking", "score"), PAGE_LINKS["leaderboard"]),
    ]
    if not any(word in text for word in ("open", "show", "take me", "go to", "where")):
        return None
    for words, target in routes:
        if any(word in text for word in words):
            return {
                "answer": [f"Open {target['label']} at {target['href']}. It uses the same verified records described here."],
                "citations": [target],
                "data": {"destination": target["href"]},
            }
    return None


def _search_answer(db: Session, question: str) -> dict:
    try:
        results = knowledge.search(db, question, limit=5)
    except ValueError:
        return {
            "answer": ["Type at least two characters so the search can match a concept, object or experiment."],
            "citations": [PAGE_LINKS["search"]],
            "data": {"query": question},
        }
    lines = [f"I found {results['total']} matching records in the platform."]
    links = []
    for group in ("concepts", "asteroids", "calculations", "experiments", "pages"):
        for hit in results["results"][group][:2]:
            lines.append(f"{hit['title']} — {hit['summary'][:140]}")
            links.append({"label": hit["title"], "href": hit["href"], "kind": group})
    if results["total"] == 0:
        lines = [
            "I cannot find that in the catalogue, the concept registry or the experiment registry.",
            "I will not invent a value or a citation. Try a designation such as 433, or a term such as eccentricity, delta-v or Pareto.",
        ]
    return {"answer": lines, "citations": links + [PAGE_LINKS["search"]], "data": {"query": question, "counts": results["counts"]}}


def ask(db: Session, question: str, mode: str = "scientific") -> dict:
    text = (question or "").strip()
    if len(text) < 2:
        raise ValueError("ask a question with at least two characters")
    mode = mode if mode in MODES else "scientific"
    lowered = text.lower()

    if any(word in lowered for word in ("hello", "hi ", "help", "what can you do")):
        return {
            "mode": mode,
            "intent": "help",
            "answer": [
                "I am KHAGOLANVESH INTELLIGENCE. I answer from this platform's live catalogue, calculation registry and research records.",
                "Ask about an asteroid such as 433, a concept such as eccentricity or delta-v, an experiment such as E3, the current ranking, or where to find a tool.",
                "I give links to the records I used. I say when a value is unavailable instead of guessing.",
            ],
            "citations": [PAGE_LINKS["learn"], PAGE_LINKS["search"], PAGE_LINKS["research"]],
            "data": {"registries": {"concepts": len(knowledge.CONCEPTS), "calculations": len(calc.REGISTRY)}},
        }

    navigation = _navigation_answer(text)
    if navigation:
        return {"mode": mode, "intent": "navigation", **navigation}

    for code in EXPERIMENTS:
        if re.search(rf"\b{code}\b", lowered):
            return {"mode": mode, "intent": "experiment", **_experiment_answer(code, mode)}

    if "compare" in lowered and "candidate" not in lowered:
        identifiers = _comparison_identifiers(db, text)
        if len(identifiers) >= 2:
            return {"mode": mode, "intent": "comparison", **_comparison_answer(db, identifiers, mode)}

    formula = _formula_spec(text)
    if formula is not None:
        return {"mode": mode, "intent": "formula", **_formula_answer(formula, mode)}

    if any(phrase in lowered for phrase in ("pareto", "monte carlo", "sensitivity", "robustness", "ranking", "score", "weights", "normalis", "normaliz")):
        concept = _find_concept(text)
        if concept:
            body = [concept["plain"], concept["technical"]]
            if mode != "simple" and concept.get("formula"):
                body.append("Formula: " + concept["formula"])
            body.append("Source: " + concept["source"])
            body.append("The score ranks candidates within one dataset. It does not establish mission feasibility.")
            return {
                "mode": mode,
                "intent": "decision-concept",
                "answer": body,
                "citations": [_concept_link(concept["id"]), PAGE_LINKS["leaderboard"], PAGE_LINKS["pareto"], PAGE_LINKS["robustness"]],
                "data": {"concept": concept["id"], "formula": concept.get("formula")},
            }
        return {"mode": mode, "intent": "ranking", **_ranking_answer(db, mode)}

    identifier = _asteroid_identifier(text)
    if identifier and not _exact_object(db, identifier):
        identifier = _named_object(db, text)
    if identifier:
        result = _asteroid_answer(db, identifier, mode)
        if result:
            paragraphs = list(result["answer"])
            if re.search(r"\bwill\b|\b20\d{2}\b", lowered) and any(word in lowered for word in ("happen", "impact", "hit", "approach", "predict")):
                paragraphs.append(
                    "This platform does not predict future close approaches. It reports stored orbital elements and recorded NHATS trajectory opportunities; use Horizons for an ephemeris."
                )
            return {"mode": mode, "intent": "asteroid", **{**result, "answer": paragraphs}}
        return {
            "mode": mode,
            "intent": "asteroid-missing",
            "answer": [
                f"No exact record for “{identifier}” exists in the loaded catalogue or dataset.",
                "I will not invent its properties. Give an exact designation or SPK-ID, or search the catalogue.",
            ],
            "citations": [PAGE_LINKS["catalog"], PAGE_LINKS["search"], PAGE_LINKS["audit"]],
            "data": {"object": identifier, "found": False},
        }

    if _asteroid_identifier(text) and not _exact_object(db, _asteroid_identifier(text) or ""):
        return {
            "mode": mode,
            "intent": "asteroid-missing",
            "answer": [
                f"No exact record for “{_asteroid_identifier(text)}” exists in the loaded catalogue or dataset.",
                "I will not invent its properties. A partial number is not treated as an object match. Give an exact designation or SPK-ID.",
            ],
            "citations": [PAGE_LINKS["catalog"], PAGE_LINKS["search"]],
            "data": {"object": _asteroid_identifier(text), "found": False},
        }

    if re.search(r"\d", text) and any(word in lowered for word in ("dataset", "population", "eligible", "candidates", "records")):
        return {"mode": mode, "intent": "dataset", **_ranking_answer(db, mode)}

    concept = _find_concept(text)
    if concept:
        body = [concept["plain"]]
        if mode != "simple":
            body.append(concept["technical"])
            if concept.get("formula"):
                body.append("Formula: " + concept["formula"])
            body.append("Where it appears: " + concept["page"])
        if mode == "research":
            body.append("Source: " + concept["source"])
        return {
            "mode": mode,
            "intent": "concept",
            "answer": body,
            "citations": [_concept_link(concept["id"]), {"label": "Workspace page", "href": concept["page"], "kind": "page"}],
            "data": {"concept": concept["id"], "formula": concept.get("formula"), "source": concept["source"]},
        }

    if any(word in lowered for word in ("dataset", "candidates", "population", "current data")):
        return {"mode": mode, "intent": "dataset", **_ranking_answer(db, mode)}

    searched = _search_answer(db, text)
    return {"mode": mode, "intent": "search", **searched}


def meta() -> dict:
    return {
        "name": "KHAGOLANVESH INTELLIGENCE",
        "engine": ENGINE,
        "engine_kind": "deterministic grounded guide over the live registries",
        "modes": list(MODES),
        "limits": (
            "This assistant does not use a generative language model. It answers only from "
            "the catalogue, computation profile, calculation registry, concept registry and "
            "dataset status. It cannot produce a value or a citation that is not in those records."
        ),
        "registries": {"concepts": len(knowledge.CONCEPTS), "calculations": len(calc.REGISTRY)},
        "suggested_questions": [
            "Explain eccentricity",
            "Tell me about 433 Eros",
            "What does delta-v mean?",
            "Explain the Pareto frontier",
            "Show me experiment E3",
            "Where can I download the data?",
            "What is in the current dataset?",
            "Open the knowledge tree",
        ],
    }
