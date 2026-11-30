# Limitations and scientific honesty

## Data

- **Constrained population.** The candidate set is defined by the recorded NHATS query. Objects whose
  best opportunity falls outside those thresholds are absent. It is not a catalogue of all NEAs.
- **No trajectory propagation.** All delta-v, duration, C3 and launch dates are JPL's values. The
  platform does not implement a Lambert solver or ephemeris propagation and does not claim to.
- **Opportunity mixing avoided.** `delta_v` and `duration` come from one NHATS opportunity record.
  The separate minimum-duration opportunity is reported separately. Combining them would describe a
  trajectory that does not exist in the source data.
- **Sparse physical characterisation.** In the default population only 2 of 629 objects have a
  published SBDB diameter and 628 lack albedo. Diameter is therefore dominated by the NHATS size
  interval midpoint, which is derived by JPL from absolute magnitude under assumed albedo bounds. It
  is flagged as derived everywhere and carries the half-range as an uncertainty bound.
- **Source disagreement.** NHATS OCC and SBDB condition code can differ because they may derive from
  different orbit solutions. Disagreements are listed rather than averaged or hidden.

## Model

- **Weighted sum assumptions.** Additive scoring assumes preference independence and allows full
  compensation between criteria (a very large diameter can compensate a long mission). This is a
  deliberate, documented decision-model choice, not a physical law.
- **Diameter as science proxy.** Diameter does not measure composition, volatility, value for a
  specific instrument, or mission architecture suitability.
- **Orbit condition code.** OCC measures orbit-fit quality. It is not navigation risk, targeting
  error, probability of collision, or mission success. It is excluded from the primary three-criterion
  model and available only as an explicitly exploratory criterion.
- **Duration direction.** Shorter is treated as better for operational cost. Longer stays can be
  scientifically desirable; profiles with low duration weight reflect that.
- **Threshold sensitivity.** Pareto frontier size depends on the active criteria and the population;
  it is not a fixed property of an asteroid.

## Monte Carlo

- Frequencies are observed outcomes of the chosen Dirichlet distribution over weights. They describe
  **preference sensitivity**, not physical probability.
- With α = 1, samples include extreme weight vectors near the simplex corners. Those extremes
  legitimately produce large rank swings. Use larger α to concentrate near equal weights.
- Results are conditional on the dataset snapshot and normalisation method; changing either changes
  the statistics.

## Engineering

- Single-node SQLite by default; not designed for concurrent multi-writer production traffic.
- On a host with an ephemeral filesystem (for example a free Render instance without a disk), the
  default SQLite file is discarded on every restart and deploy. Set `DATABASE_URL` to a hosted
  PostgreSQL database (Neon's free tier is sufficient) to keep profiles, snapshots and run history.
- Exported report files are written to the data directory, which is ephemeral on such hosts; the
  export records persist with PostgreSQL but the generated files behind them may not.
- Background jobs are in-process threads. A process restart interrupts a running job; the job remains
  stored as `running` and can be retried manually.
- No authentication is included. The application is intended as a public educational research tool;
  do not expose export or pipeline endpoints on an untrusted network without adding access control.
- PDF rendering is not implemented; Markdown, CSV, JSON, ZIP and SVG chart exports are native.
- Browser end-to-end automation is not included; a manual workflow checklist is documented in
  `docs/reproducibility.md`.

## What is explicitly not claimed

- That any asteroid is the best target in an absolute sense.
- That Monte Carlo frequencies predict mission success.
- That the diameter estimate is a measurement.
- That OCC predicts navigation difficulty.
- That the platform optimises trajectories.
