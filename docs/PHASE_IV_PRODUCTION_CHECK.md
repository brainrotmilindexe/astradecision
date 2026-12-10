# Phase IV Production Check

Verification of the deployed system at `https://astradecision.onrender.com`
after the Phase IV commit (`4ac5070`, 10 December 2026).

## Deployment

| Check | Result |
|---|---|
| `GET /api/compute/registry` | 200, `calc-1.0.0`, 9 documented calculations |
| `GET /api/research/overview` | 200, E1–E6 definitions present |
| `/research-studio` page and bundle | 200; the JavaScript bundle contains the new page |
| Catalogue ingest after restart | completed automatically (43,553 objects) |
| NHATS research population | not acquired on this free instance (unchanged deployment limit) |

## Individual asteroid (production)

`GET /api/compute/asteroid/433` returned:

| Quantity | Production value | Local value |
|---|---|---|
| Perihelion q | 1.1330118 AU | 1.1330118 AU |
| Aphelion Q | 1.7829882 AU | 1.7829882 AU |
| Period T | 643.035149387 d | 643.035149387 d |
| Mean motion | 0.559844979 °/d | 0.559844979 °/d |
| Specific energy | -1.01479e-4 AU²/d² | -1.01479e-4 AU²/d² |
| Derived group | Amor | Amor |
| Published diameter | 16.84 km, Verified | 16.84 km, Verified |
| Accessibility | Not calculable (no NHATS record) | Not calculable |
| Provenance | 26 records created, digest `47120b61…` | same |

## Batch and export (production)

`POST /api/compute/batch` with `433, 1943` returned two rows, and
`?format=csv` returned the same values as a CSV attachment.

## Research snapshot and manuscript (production)

A catalogue snapshot was created on the deployed instance:

- snapshot `a6921d5d-…`, checksum `06582a10…`;
- `POST /reproduce` returned `identical: true` with the recomputed checksum
  `06582a10…` (same bytes, 16.1 s);
- the manuscript built from it contains 21 numerical claims, all verified
  (`mismatches: []`);
- exports: PDF 26,044 B (4 pages, valid PDF 1.4), DOCX 6,942 B (valid OOXML),
  JSON 27,419 B whose `snapshot_uid` equals the selected snapshot;
- `/api/research/consistency/{uid}` reports equal stored and recomputed
  checksums.

The NHATS multi-criteria manuscript (35 claims, 7,228 candidates, 68 Pareto)
was generated and verified on the local instance, because the free production
host has no completed NHATS acquisition. That limitation predates Phase IV.

## Regression fix found by this check

Reproducing a catalogue snapshot initially failed: the stored configuration
omitted `dataset_kind`, so the rebuild defaulted to the NHATS domain. Fixed in
`research_data.py` and covered by
`test_catalogue_snapshot_is_reproducible`. After redeployment, the production
reproduction above passed.

## Test count

The full local suite now reports **202 passed** in 38 s. The
`PHASE_IV_TESTING_REPORT.md` figure of 201 was recorded before the catalogue
reproduction regression test was added.
