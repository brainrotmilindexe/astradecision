# Report generation

Reports are built from a **recorded analysis run**, never from a template with sample
numbers.

## Endpoints

| Method | Path | Returns |
| --- | --- | --- |
| GET | `/api/reports` | Runs that can be reported, with both links |
| GET | `/api/reports/{uid}.md` | Markdown report as a download |
| GET | `/api/reports/{uid}.json` | The same run as structured data |

Every ranking, Pareto, Monte Carlo and scenario execution stores an `AnalysisRun` row
with its configuration, result, seed, input digest, model version and duration. The
report is generated from that row plus its dataset snapshot.

## Report contents

1. Objective
2. Method, including the scoring equation and the missing-data policy
3. Dataset: snapshot UID, endpoints, query parameters, counts, checksum
4. Candidate selection rules (the filters actually recorded)
5. Criteria table: direction, unit, weight and source per criterion
6. Results: summary statistics and the stored top candidates, or Monte Carlo stability
   and winners
7. Reproducibility: run UID, seed, input digest, versions, duration
8. Limitations

Numbers in the report come from the stored result. Where a value was not recorded, the
report prints an em dash rather than a guess.

## Formats

- **Markdown** — readable in any editor, and prints to PDF from the browser
  (`Ctrl/Cmd + P` → *Save as PDF*). The endpoint's `formats` field states this.
- **JSON** — the run, configuration, dataset metadata and limitation list, for
  downstream processing.
- **CSV** — a ranking export already exists at `/api/exports` and is unchanged.

Server-side PDF rendering is not implemented: it would add a rendering dependency for
output the browser already produces.

## Provenance

Each report names its analysis UID. `GET /api/analysis/runs/{uid}` returns the same run
directly, and the input digest identifies the exact candidate rows used, so a reader can
check that the report and the run agree.

## Limits

- A ranking run stores the top 25 candidates, not the whole ranking. The report says so
  and points to the analysis endpoint for the full list.
- A Monte Carlo report describes preference uncertainty under the chosen Dirichlet
  parameters. It is not a physical probability statement.
