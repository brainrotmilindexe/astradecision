# Data sources

## NASA/JPL NHATS API

Endpoint: `https://ssd-api.jpl.nasa.gov/nhats.api` · documentation:
`https://ssd-api.jpl.nasa.gov/doc/nhats.html` · version used: 1.3.

### Summary mode (population)

Query parameters used by default:

| Parameter | Value | Meaning |
|---|---|---|
| `dv` | 6 | maximum total delta-v (km/s) |
| `dur` | 360 | maximum total duration (days) |
| `stay` | 8 | minimum stay (days) |
| `launch` | 2020-2045 | launch window |

Fields consumed: `des`, `fullname`, `orbit_id`, `h`, `min_size`, `max_size`, `occ`, `min_dv`
(`dv`, `dur`), `min_dur` (`dv`, `dur`), `n_via_traj`, `obs_start`, `obs_end`, `obs_mag`, `obs_flag`,
`radar_obs_a`, `radar_snr_a`, `radar_obs_g`, `radar_snr_g`.

Important details:

- **`min_size` / `max_size` are in metres.** Converted to kilometres once, explicitly.
- **`min_dv` and `min_dur` are different trajectories.** `min_dv.dv` pairs with `min_dv.dur`;
  `min_dur.dur` pairs with `min_dur.dv`. They are never mixed.
- **`occ` is the orbit condition code** (0 = well constrained, 9 = extremely uncertain). It is a
  quality measure of the fitted orbit, not a navigation-risk score.
- The summary is conditioned on the query constraints. It is not a global optimum over all
  opportunities.

### Object-detail mode

`?des=<designation>` returns `min_dv_traj` and `min_dur_traj`, each with `tid`, `dv_total`,
`dur_total`, `dur_out`, `dur_at`, `dur_ret`, `launch`, `c3`, `v_dep_earth`, `dec_dep`,
`vrel_arr_neo`, `vrel_dep_neo`, `v_arr_earth`, `dec_arr`, `vrel_arr_earth`, `dv_dep_park`.

These are presented as two distinct opportunities in the candidate profile. The platform labels them
explicitly and warns against combining them.

## NASA/JPL SBDB query API

Endpoint: `https://ssd-api.jpl.nasa.gov/sbdb_query.api` · version used: 1.0.

One bulk request retrieves the NEO physical-property table:

```
fields=full_name,pdes,H,diameter,albedo,class,condition_code,spkid,pha
sb-kind=a
sb-group=neo
```

The columnar response (`fields` + `data`) is zipped into row dictionaries. Matching uses normalised
designations: numbered objects by integer value, provisional designations by canonical uppercase
string, plus identifiers extracted from `full_name` (leading number and parenthesised alternate
designations).

Observed availability in the current population: only 2 of 629 small NHATS objects have a published
SBDB diameter, and albedo is unavailable for 628. This is a genuine property of the source data and is
reported rather than papered over.

## NASA/JPL SBDB object API

Endpoint: `https://ssd-api.jpl.nasa.gov/sbdb.api?sstr=<des>&phys-par=1&full-prec=1`.

Used when a candidate profile is opened. Returns physical parameters with value, sigma, units,
description, reference and notes, plus orbit metadata (`condition_code`, `data_arc`, `rms`, `moid`,
elements). Responses are cached on disk for 24 hours with their retrieval timestamp and can be
force-refreshed from the profile.

## Data handling rules

- Raw payloads are written before any transformation; the checksum sidecar allows verification.
- HTTP failures are surfaced, not masked. Acquisition failure leaves the previous snapshot active.
- Missing values are preserved as `NULL` and counted in the audit report.
- Derived diameters are flagged and carry their derivation method.
- NHATS OCC and SBDB condition code are cross-checked; disagreements are listed for inspection
  because the two fields can be computed from different orbit solutions.

## Rate limiting and etiquette

Requests are serialised with a minimum 0.6 s interval per host. Retries use exponential backoff for
timeouts, transport errors, HTTP 429 and 5xx responses; other 4xx responses are surfaced immediately
with the JPL error message.

## Attribution

NHATS data: NASA/JPL CNEOS, *Accessible NEAs*. SBDB data: NASA/JPL Solar System Dynamics. Data remain
subject to NASA/JPL terms of use.
