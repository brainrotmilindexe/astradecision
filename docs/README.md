# KHAGOLANVESH documentation

This index points to documentation that describes the implemented platform. A
capability that is partial or unavailable is labelled as such.

## Start here

| Document | Description |
|---|---|
| [../README.md](../README.md) | Project introduction, install, run and deploy |
| [KHAGOLANVESH_STATUS.md](KHAGOLANVESH_STATUS.md) | Implemented, partial, blocked and missing capabilities |
| [../KHAGOLANVESH_FINAL_QUALITY_AUDIT.md](../KHAGOLANVESH_FINAL_QUALITY_AUDIT.md) | Phase VI independent quality audit and verdict |
| [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) | Scientific and engineering limits |

## Architecture

| Document | Description |
|---|---|
| [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) | Components, request lifecycle, persistence, jobs |
| [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md) | Catalogue and research data model |
| [DATA_PROVENANCE_ARCHITECTURE.md](DATA_PROVENANCE_ARCHITECTURE.md) | Raw payloads, checksums and audit trail |
| [API_DOCUMENTATION.md](API_DOCUMENTATION.md) | Endpoint reference and examples |
| [../research/PRESERVATION.md](../research/PRESERVATION.md) | Frozen baseline and evidence map |

## Science

| Document | Description |
|---|---|
| [SCIENTIFIC_METHODOLOGY.md](SCIENTIFIC_METHODOLOGY.md) | Population, criteria, normalisation, scoring, Pareto |
| [SCIENTIFIC_COMPUTATION_ENGINE.md](SCIENTIFIC_COMPUTATION_ENGINE.md) | Shared computation engine and status model |
| [CALCULATION_REGISTRY.md](CALCULATION_REGISTRY.md) | Nine documented calculations |
| [DECISION_ENGINE.md](DECISION_ENGINE.md) | Multi-criteria decision model |
| [SCIENTIFIC_VALIDATION_REPORT.md](SCIENTIFIC_VALIDATION_REPORT.md) | Validation evidence |
| [ORBITAL_VISUALIZATION.md](ORBITAL_VISUALIZATION.md) | Orbit drawing method |
| [RESEARCH_SNAPSHOT_SPECIFICATION.md](RESEARCH_SNAPSHOT_SPECIFICATION.md) | Snapshot fields and checksum rules |
| [REPRODUCIBILITY.md](REPRODUCIBILITY.md) | How to reproduce a result |

## Research outputs

| Document | Description |
|---|---|
| [RESEARCH_DATA_PIPELINE.md](RESEARCH_DATA_PIPELINE.md) | Snapshot to values to manuscript |
| [PAPER_GENERATION_SYSTEM.md](PAPER_GENERATION_SYSTEM.md) | Manuscript blocks and claim verification |
| [CLAIM_TO_EVIDENCE_MAPPING.md](CLAIM_TO_EVIDENCE_MAPPING.md) | Claim paths and evidence |
| [REPORT_GENERATION.md](REPORT_GENERATION.md) | Export formats |
| [SCENARIO_WORKSPACE.md](SCENARIO_WORKSPACE.md) | Scenario configurations |
| [ADVANCED_FEATURES.md](ADVANCED_FEATURES.md) | Advanced research workspaces |

## Operations

| Document | Description |
|---|---|
| [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) | Local, Docker and Render deployment |
| [TESTING_REPORT.md](TESTING_REPORT.md) | Automated and browser test results |
| [PERFORMANCE_REPORT.md](PERFORMANCE_REPORT.md) | Measured performance |
| [REGRESSION_TESTS.md](REGRESSION_TESTS.md) | Regression coverage |
| [PHASE_VII_REPOSITORY_REPORT.md](PHASE_VII_REPOSITORY_REPORT.md) | Repository transformation, hygiene and preservation report |
| [../SECURITY.md](../SECURITY.md) | Security policy and reporting |

## Product behaviour

| Document | Description |
|---|---|
| [KHAGOLANVESH_INTELLIGENCE.md](KHAGOLANVESH_INTELLIGENCE.md) | Assistant contract and limits |
| [PHASE_V_INFORMATION_ARCHITECTURE.md](PHASE_V_INFORMATION_ARCHITECTURE.md) | Navigation and entry layers |
| [PHASE_V_KNOWLEDGE_SYSTEM.md](PHASE_V_KNOWLEDGE_SYSTEM.md) | Knowledge tree and concept registry |
| [PHASE_V_THEME_SYSTEM.md](PHASE_V_THEME_SYSTEM.md) | 100-theme system |
| [PHASE_V_ACCESSIBILITY_REPORT.md](PHASE_V_ACCESSIBILITY_REPORT.md) | Accessibility checks |
| [PHASE_V_PERFORMANCE_REPORT.md](PHASE_V_PERFORMANCE_REPORT.md) | Phase V performance measurements |
| [PHASE_V_PRESERVATION_VERIFICATION.md](PHASE_V_PRESERVATION_VERIFICATION.md) | Preservation checks |

## History

Phase IV and Phase V reports record how the platform reached its current state.
They are kept as history and are not rewritten. Where an older report quotes a
test count or a limitation that has since changed, the current source is
[KHAGOLANVESH_STATUS.md](KHAGOLANVESH_STATUS.md),
[TESTING_REPORT.md](TESTING_REPORT.md) and
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## Repository and naming

The product is KHAGOLANVESH. The repository, Python package, Docker service and
deployed host keep the identifier `astradecision` so existing links and the
Render integration continue to work. Environment variables accept both
`ASTRADECISION_*` and `KHAGOLANVESH_*`, with the legacy name taking priority.

A repository rename is a separate decision. It must be authorised before it is
performed because it changes the canonical URL and the deployment connection.

## Documentation rules

1. Describe only behaviour that exists.
2. Label planned or incomplete work explicitly.
3. Do not change a scientific conclusion while editing prose.
4. Keep the frozen baseline and original evidence intact.
5. Update this index when a document is added, moved or removed.
