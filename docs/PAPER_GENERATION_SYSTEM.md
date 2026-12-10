# Paper Generation System

## Principle

The manuscript generator (`backend/app/services/paper.py`) reads one stored
research snapshot and formats values that already exist in it. It does not
estimate, round into existence or type any number. Every numerical statement is
registered as a claim with the output path it came from.

## Pipeline

1. Load the snapshot (`research_snapshots`).
2. Build a block list: title, 13 numbered sections, tables, equations, figures,
   lists and a closing note.
3. For each numeric statement, read the value from `snapshot.outputs` by dotted
   path and register a claim.
4. Render the same blocks to Markdown, DOCX and PDF.
5. Store the manuscript with its claim map, checksum and snapshot checksum.
6. Verify every claim by re-reading its path
   (`paper.verify_claims` → `{verified: true, claims: N, mismatches: []}`).

## Sections

| # | Section | Content source |
|---|---|---|
| — | Title | dataset kind and scope |
| — | Abstract | population, Pareto size, leader, Monte Carlo frequency, checksum |
| — | Keywords | fixed keyword list |
| 1 | Introduction | framing text only |
| 2 | Research background | JPL SBDB and NHATS roles |
| 3 | Research questions | RQ1–RQ4 |
| 4 | Dataset and sources | Table 1 from the snapshot's dataset block |
| 5 | Methodology | normalisation, weighted sum, Pareto, Dirichlet |
| 6 | Mathematical formulation | Eq. 1–7 from the calculation registry |
| 7 | Experimental design | Table 2, E1–E6 with their real status |
| 8 | Results | Tables 3–8 and Figures 1–3 from the bundle |
| 9 | Discussion | interpretation with explicit qualifiers |
| 10 | Limitations | listed, including unavailable analyses |
| 11 | Conclusion | traceability statement |
| 12 | Future research | open work, no invented results |
| 13 | References | verified bibliography (JPL APIs, constants, H-G paper) |

## Claims

Example claim record:

```json
{
  "id": "C05",
  "section": "Abstract",
  "label": "Score of the leading candidate",
  "path": "ranking.top.0.score",
  "value": 0.560337,
  "unit": "",
  "formatted": "0.5603",
  "calculation_id": "analysis.weighted_score",
  "snapshot_uid": "6f319df4-...",
  "dataset_uid": "82521f02-...",
  "status": "available"
}
```

`GET /api/research/papers/{uid}/claims` returns the full map plus verification.
A missing value is registered as `status: "unavailable"` and is written as
"unavailable" — never as a number.

## Formats

| Format | Endpoint | Notes |
|---|---|---|
| Markdown | `/api/research/papers/{uid}/file/md` | source of truth for the text |
| JSON | `.../file/json` | blocks, claims, verification, disclaimer |
| DOCX | `.../file/docx` | Office Open XML written with the standard library |
| PDF | `.../file/pdf` | paginated text layout, tables as aligned rows |
| CSV | `.../file/csv` | the claim-to-evidence table |

All formats are rendered from the stored block list, so they cannot disagree.

## Figures

SVG figures are served from the snapshot:
`/api/research/snapshots/{uid}/figures/{name}.svg` for `score_histogram`,
`score_vs_delta_v` and `monte_carlo_winners`. Each figure carries the snapshot UID
and dataset UID in its footer. DOCX and PDF reference the figure file; the SVG is
the authoritative copy.

## Honest limits

- The PDF is a plain text layout (Helvetica/Courier), not typeset mathematics.
  Equations are rendered as plain-text expressions; the registry holds the
  canonical definitions.
- DOCX and PDF do not embed the SVG images; they name the figure file.
- The manuscript is software-generated. It is not peer reviewed and must not be
  described as publication-ready.
- Section prose is generated from templates; the researcher may edit it, but the
  numerical claims remain bound to the snapshot.
