# Data provenance

Astradecision holds two datasets that never mix. Each value on screen is traceable to
one of them, and the interface says which.

| Domain | Source | Rows | Used for |
| --- | --- | --- | --- |
| Research population | NASA/JPL NHATS summary JSON, frozen query `dv≤12 km/s, dur≤450 d, stay≥8 d, launch 2020–2045` | 7,228 candidates | Ranking, Pareto, Monte Carlo, reports |
| NEO catalogue | NASA/JPL SBDB query (`sb-group=neo`) with orbital and physical fields | 43,552 objects | Catalogue browser, relationship explorer, orbit workspace |

They are separate tables, separate endpoints and separate pages. The catalogue never
takes part in scoring and the research population is never merged into catalogue counts.

## How a value is classified

Every field exposed by `/api/explore/variables` and the catalogue payload carries one of
three classes:

- **published** — returned by JPL as-is (`a_au`, `e`, `i_deg`, `q_au`, `h_mag`, orbit
  class).
- **derived** — computed by this platform from published values using a documented
  formula: perihelion `q`, aphelion `Q`, orbital period from Kepler's third law, and
  diameter from absolute magnitude and an assumed albedo.
- **estimated** — a diameter or albedo published as an estimate rather than a measured
  size. The interface labels these as estimates and never writes "measured diameter".

## Missing data

Missing means missing. A NULL stays NULL in the database, is excluded from a plot, a
correlation or a score, and is counted in the coverage column of the population table.
No value is imputed, and no default is substituted. The population table shows, per
variable, present count, missing count and coverage share, so the user can see that
for example diameter is available for only a few percent of the catalogue.

## Retrieval record

Each acquisition writes a snapshot row: source endpoint, query parameters, retrieval
timestamp, record counts, rejected counts and a checksum of the stored rows. The raw API
response is kept verbatim and is downloadable through `/api/data/raw/{kind}`. Reports
quote the snapshot UID, so a report can be tied back to the exact bytes retrieved.

## Validation

Records are rejected rather than repaired when a required orbital element is missing or
non-physical (for example `e ≥ 1` for a bound orbit, or a non-positive semi-major axis).
The rejection count and reasons appear in the catalogue status and in the data audit
page. Rejections are counted, never silently dropped.

## What the platform does not claim

- The catalogue is an **observed** sample, biased toward large, bright and
  well-observed objects. Distributions describe detections, not the true population.
- A potentially hazardous asteroid classification is a size-and-orbit criterion. It is
  not a statement that the object will impact Earth.
- Numerical outliers (MAD-based) are unusual values, not data errors, and not
evidence of a physical anomaly.
- An updated database record can mean a new observation or a new orbit solution. It is
  not evidence that the object itself changed.

## Related documents

- `docs/DATA_ARCHITECTURE.md` — storage layout and ingestion internals.
- `docs/DECISION_ENGINE.md` — how research-population values become a score.
- `docs/ADVANCED_FEATURES.md` — which surfaces expose which domain.
