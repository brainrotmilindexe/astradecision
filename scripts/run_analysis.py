#!/usr/bin/env python3
"""Run a reproducible analysis from the command line.

Examples:
    python scripts/run_analysis.py rank --weights delta_v=0.5,duration=0.3,diameter=0.2
    python scripts/run_analysis.py monte-carlo --simulations 10000 --seed 20261129
    python scripts/run_analysis.py pareto
    python scripts/run_analysis.py sensitivity
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database.session import SessionLocal, init_db  # noqa: E402
from app.services import analysis  # noqa: E402


def parse_weights(text: str) -> dict[str, float]:
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        out[key.strip()] = float(value)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="ASTRADECISION analysis CLI")
    parser.add_argument("command", choices=["rank", "pareto", "monte-carlo", "sensitivity", "statistics"])
    parser.add_argument("--criteria", default="delta_v,duration,diameter")
    parser.add_argument("--weights", default="delta_v=0.3333333,duration=0.3333333,diameter=0.3333334")
    parser.add_argument("--normalization", default="minmax", choices=["minmax", "percentile"])
    parser.add_argument("--simulations", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=20261129)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    request = {
        "criteria": [c.strip() for c in args.criteria.split(",")],
        "weights": parse_weights(args.weights),
        "renormalize_weights": True,
        "normalization": args.normalization,
        "simulations": args.simulations,
        "seed": args.seed,
        "top_k": args.top_k,
        "limit": args.limit,
    }
    try:
        if args.command == "rank":
            result = analysis.run_ranking(db, {**request, "include_baseline": True, "persist": True})
            print(json.dumps({
                "analysis_uid": result["analysis_uid"],
                "population": result["population"],
                "weights": result["weights"],
                "top": result["top"][: args.limit],
            }, indent=2))
        elif args.command == "pareto":
            result = analysis.run_pareto(db, request)
            print(json.dumps({"analysis_uid": result["analysis_uid"], "summary": result["summary"],
                              "frontier": [c["des"] for c in result["frontier"][:20]]}, indent=2))
        elif args.command == "monte-carlo":
            result = analysis.run_monte_carlo(db, request)
            print(json.dumps({"analysis_uid": result["analysis_uid"], "config": result["config"],
                              "stability": result["result"]["stability"],
                              "winners": result["result"]["scenario_winners"][:10]}, indent=2))
        elif args.command == "sensitivity":
            result = analysis.run_sensitivity(db, request)
            print(json.dumps({"analysis_uid": result["analysis_uid"],
                              "normalization": result["result"]["normalization_comparison"],
                              "filter_sensitivity": result["result"]["filter_sensitivity"]}, indent=2))
        else:
            result = analysis.run_statistics(db, request)
            print(json.dumps({"descriptive": result["result"]["descriptive"],
                              "correlations": result["result"]["correlations"],
                              "normalization": result["result"]["normalization_comparison"]}, indent=2))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
