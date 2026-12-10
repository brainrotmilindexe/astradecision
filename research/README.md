# Research area

This directory is the entry point to the scientific record of KHAGOLANVESH. It
does not duplicate the data. It explains where the evidence lives and how to
check it.

| Item | Location |
|---|---|
| Frozen E1 evidence | `backend/app/resources/experiment1.json` |
| Snapshot specification | `docs/RESEARCH_SNAPSHOT_SPECIFICATION.md` |
| Scientific method | `docs/SCIENTIFIC_METHODOLOGY.md` |
| Calculation registry | `docs/CALCULATION_REGISTRY.md`, `GET /api/compute/registry` |
| Validation evidence | `docs/SCIENTIFIC_VALIDATION_REPORT.md` |
| Reproducibility guide | `docs/REPRODUCIBILITY.md` |
| Claim-to-evidence map | `docs/CLAIM_TO_EVIDENCE_MAPPING.md` |
| Final quality audit | `KHAGOLANVESH_FINAL_QUALITY_AUDIT.md` |

## Experiment status

| ID | Experiment | Status | How to inspect |
|---|---|---|---|
| E1 | Accessibility constraints and candidate population | Frozen | Research studio → Experiments; served from the recorded bundle |
| E2 | Decision preference and weight sensitivity | Recomputable | Research studio → Experiments → Run |
| E3 | Monte Carlo uncertainty and robustness | Recomputable, seeded | Research studio → Experiments → Run |
| E4 | Pareto optimality and mission trade-offs | Recomputable | Research studio → Experiments → Run |
| E5 | Candidate population and dataset-size sensitivity | Unavailable | Returns `not_available`; needs two complete acquisitions |
| E6 | Alternative ranking methods | Recomputable | Research studio → Experiments → Run |

"Recomputable" means the code and the stored snapshot exist and the experiment
runs. It does not mean the result is a new scientific finding.

## Rules for this directory

- Do not edit the frozen evidence to make a test pass.
- Do not present an exploratory result as a verified original finding.
- Record the snapshot, configuration and seed with any new result.
- Keep raw payloads and their checksums.
- State an unavailable experiment as unavailable.

See [PRESERVATION.md](PRESERVATION.md) for the evidence map and reproduction
commands.
