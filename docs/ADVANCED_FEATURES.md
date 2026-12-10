# Advanced features (Phase III)

This page lists what Phase III added, where it lives and what it does not do.

## 1. Catalogue analytics — `/explore`

Backend: `services/explore.py`, `api/routes_explore.py`.
Frontend: `pages/Explore.tsx`, `lib/explore.ts`.

| Endpoint | Purpose |
| --- | --- |
| `GET /api/explore/variables` | The plottable catalogue variables, with unit and value class |
| `GET /api/explore/scatter?x&y&group&pha_only&limit` | Relationship between two properties |
| `GET /api/explore/population` | Per-variable statistics, coverage and robust outliers |
| `GET /api/explore/similar/{spkid}` | Nearest catalogue neighbours under a stated metric |

Design rules:

- **Correlation and the least-squares line use every matching record.** Only the drawn
  points are reduced, by a systematic every-kth sample, and the response states the
  sample it used.
- Points outside the 1st–99th percentile are held back by default so the axes stay
  readable. The page says how many were withheld, and a toggle shows the full range.
- Missing values are excluded from a relationship, never replaced by zero.
- The scatter is a link: selecting a point opens that object's catalogue profile.
- Similarity is Euclidean distance in a standardised space of
  `log10(a)`, `e`, `i` and `q`. The metric, the scales and the population size are in
  the response. Similarity is not evidence of common origin.

Limitation: the catalogue is an **observed** sample. The page states this on every
visit, because discovery bias decides what the distributions look like.

## 2. Multi-orbit workspace — `/orbits`

Frontend: `pages/Orbits.tsx`. Uses the existing catalogue API for search and elements.

- Up to six orbits drawn together, each from `a`, `e` and `i`.
- Earth's 1 AU circle for scale, optional apsis markers, optional labels, reset.
- No new backend: the orbit geometry is computed in the browser from published elements.

Limitation: this is a static drawing of osculating elements at the reported epoch. It
is **not** a propagation, an ephemeris or a close-approach assessment, and the page
says so under the plot.

## 3. Scenario workspace — `/scenarios`

Backend: `models/scenario.py`, `api/routes_scenarios.py`.
Frontend: `pages/Scenarios.tsx`, `lib/scenarios.ts`.

- Save a named configuration: criteria, weights, normalisation, filters.
- Weights are rescaled to sum to 1 in the browser before saving, and validated again
  by the API.
- Running a scenario calls the existing ranking engine with `persist=True`, so the
  result is a normal analysis run with a configuration, an input digest and a duration.
- Every top candidate can be explained: raw value, normalised value, weight,
  contribution and share of the final score.

## 4. Report generator — `/api/reports/*`

Backend: `services/reports.py`, `api/routes_reports.py`.

- `GET /api/reports` lists runs that can be reported.
- `GET /api/reports/{uid}.md` returns a Markdown report built from the stored run.
- `GET /api/reports/{uid}.json` returns the same run as structured data.

The report contains objective, method, dataset provenance, filters, criteria and
weights, results, reproducibility items (seed, input digest, versions) and the
limitations list. It is generated from the record, not written by hand.

PDF is **not** generated on the server. The Markdown report prints to PDF from the
browser print dialog; the endpoint states this.

## 5. Not implemented in Phase III

| Feature requested | Status | Reason |
| --- | --- | --- |
| TOPSIS / VIKOR | Not built | Would add a second scoring method; the brief also requires documenting and validating each method. Weighted sum, percentile normalisation and Pareto already cover the comparison need, and adding an unvalidated method would weaken the scientific claim. |
| Time-based orbit propagation | Not built | Requires a propagator and an epoch-accurate state vector. The catalogue holds osculating elements at one epoch; animating them would imply precision that is not there. |
| Saved watchlists | Not built | Needs an account model or explicit local storage with a change-detection rule. Not started rather than half-built. |
| PDF generation on the server | Not built | Needs a rendering dependency; the browser print path is honest and sufficient. |
