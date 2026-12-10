# KHAGOLANVESH — Final Quality Audit (Phase VI)

**Audit date:** 10 December 2026
**Scope:** the complete running application, local deployment and production deployment at https://astradecision.onrender.com
**Method:** source inspection, live API calls, independent numerical recomputation, browser journeys, automated backend tests and production verification.
**Final verdict:** **READY WITH MINOR LIMITATIONS**

---

## A. Executive summary

KHAGOLANVESH was tested as a running scientific platform, not as source code alone. The audit covered every page, the shared computation engine, the frozen NHATS baseline, the research pipeline, exports, the deterministic assistant, the theme library, mobile layouts and deployment.

The platform is scientifically consistent. Independent recomputation reproduced every orbital value checked, the ranking arithmetic and normalisation, Pareto dominance, seeded Monte Carlo output and the stored snapshot checksum. The full backend suite passes: **232 tests**. The frontend type-check and production build pass.

Seven confirmed defects were found and repaired during the audit:

1. Home and Download centre reported **0 ranked candidates** because they read a field the API does not return.
2. A calculation node labelled "Diameter from absolute magnitude and albedo" displayed a **published** diameter under that label.
3. The assistant treated **any number** in a question as an asteroid identifier. A formula question returned an unrelated asteroid profile.
4. The assistant **ignored the second object** in a comparison request.
5. The dataset-count question path crashed because it read a non-existent `snapshot_uid` attribute.
6. The Download centre **overflowed horizontally** on mobile and tablet.
7. Catalogue search ranked a substring match (**Anteros**) above the exact match (**Eros**).

Two hardening changes were added: standard security headers and a content security policy, and exact-match-first search ordering.

The repaired build was deployed and re-verified on production. The production site serves the catalogue, the computation profile, the assistant, exports and the full interface. Production does **not** hold the NHATS mission dataset (the instance uses ephemeral SQLite), so mission ranking, experiment and manuscript journeys are verified on the local deployment and are **blocked/unverified on production**. This is a documented operational limit, not a code defect.

No critical or high-severity defect remains open.

---

## B. Feature-by-feature audit

Status legend: **Works** = exercised on the running build; **Works (local)** = needs the NHATS dataset, verified locally; **Partial** = present with a documented limit; **Not available** = honestly reported as unavailable.

| Feature | Result | Evidence |
|---|---|---|
| Home / mission control | Works | Loads, live catalogue status, correct "7,228 eligible candidates" after fix |
| NEO catalogue list | Works | 43,552 objects, pagination with no overlap, server-side filters |
| Catalogue search | Works | "Eros" returns 433 first after fix; broad "2024" search 3,124 hits in 278 ms |
| Asteroid detail page | Works | (433) Eros record with SBDB provenance and derived orbit |
| Computation profile | Works | 26 quantities for 433; section statuses Verified / Calculated / Not calculable |
| Orbital values and formulas | Works | q, Q, T, n independently reproduced to 1e-9 |
| Physical characteristics | Works | Published diameter wins; H-albedo path labelled; missing albedo gives no diameter |
| Knowledge tree (`/learn`) | Works | Branching explanation with sources and concepts |
| Unified search | Works | 6 delta-v matches across concepts, calculations, experiments, pages |
| Glossary | Works | 30+ concepts with plain, technical and source text |
| Mission lab / ranking | Works (local) | 7,228 ranked, 1,000 returned with documented `returned` count |
| Weight sliders | Works (local) | Changing delta-v weight to 0 changed the leader from 2021 GB to 136618 |
| Pareto / trade-offs | Works (local) | 68-member frontier; no sampled frontier member was dominated |
| Robustness / Monte Carlo | Works (local) | Seeded run reproducible; different seed differs; frequencies sum to 1 |
| Candidate comparison | Works (local) | Two candidates produce radar, contributions and comparison matrix |
| Research studio | Works (local) | Computed 26 quantities for 433; snapshots, manuscripts, experiments |
| Experiments E1–E6 | Works (local) | E1 frozen, E2/E3/E4/E6 computed, E5 honest "not_available" |
| Snapshot reproduction | Works (local) | Recomputed checksum identical to stored checksum |
| Manuscript generation | Works (local) | 35 claims verified; MD 13 KB, JSON 38 KB, DOCX 8 KB, PDF 34 KB / 5 pages, CSV 3.9 KB |
| Download centre | Works | 35 API links; catalogue CSV 6.17 MB / 43,558 lines with provenance header |
| Citation export | Works | BibTeX, APA and plain text generated from the live snapshot |
| Pipeline control | Partial | UI present; live acquisition depends on JPL network access |
| Data and audit page | Works | Checksums, counts, provenance and exclusions shown |
| Methodology | Works | Registry JSON (9 calculations), worked example, formula documentation |
| KHAGOLANVESH Intelligence | Works | Grounded answers with records and links; no fabricated values |
| Theme gallery | Works | 100 themes, all applied, all unique, tested on desktop and mobile |
| API documentation (`/api/docs`) | Works | OpenAPI page served |
| Live NEO tracker | Partial | Depends on NASA NeoWs availability and optional API key |
| Saved comparison selection | Works | Persisted through reload via local storage |

---

## C. End-to-end journey results

| Journey | Result | Notes |
|---|---|---|
| **A. Asteroid exploration** | **Pass (local)** | Home → catalogue → search → (433) Eros → orbit → physical → provenance. Search relevance fix verified. |
| **B. Scientific calculations** | **Pass (local)** | 433 profile, 26 quantities, formulas and independent recomputation match. Export links valid. |
| **C. Research investigation** | **Pass (local)** | Research studio computed the profile, reproduced a snapshot and served a verified manuscript with 35 claims. |
| **D. Decision support** | **Pass (local)** | Weight change re-ran ranking; Pareto frontier consistent; comparison of two candidates rendered a matrix and charts. |
| **E. AI assistant** | **Pass** | Profile, comparison, formula, navigation, dataset count, missing object, prediction limit. Production spot-checked. |
| **F. Publication and export** | **Pass (local)** | MD, JSON, DOCX, PDF, CSV, figures, citations and catalogue CSV validated by content and file signature. |
| **G. Returning user** | **Pass** | Theme and comparison selection persist across reload; saved profiles and snapshots are stored server-side. |
| **Production mission journeys** | **Blocked** | Production has no NHATS snapshot (`has_data: false`), so ranking, experiments and manuscripts cannot run there. Interface states this honestly. |

---

## D. Scientific validation

### Orbital mechanics (433 Eros)

| Quantity | Application | Independent check | Result |
|---|---|---|---|
| Perihelion q | 1.1330118 AU | a(1−e) = 1.1330118 AU | Match |
| Aphelion Q | 1.7829882 AU | a(1+e) = 1.7829882 AU | Match |
| Period T | 643.035149387 d | 2π√(a³/μ), μ = 2.959122082855911e-4 | Match to 1e-9 d |
| Mean motion n | 0.559844979 °/d | 360/T | Match to 1e-9 |

### Physical characteristics

- H-albedo relation `D = 1329 / √p_V · 10^(−H/5)` reproduced independently; invalid albedo (0) raises an error.
- A published diameter is never replaced by an estimate. The registry wording was corrected to say so.
- Missing albedo and missing published diameter produce **no diameter** (verified on 2024 UP27, status "Not calculable"). No value is invented.

### Multi-criteria decision analysis

- Composite score equals the sum of its contributions for all 1,000 returned rows (0 mismatches).
- Rank order follows score.
- Min-max normalisation is one affine map across the returned population (max residual 5.18e-7); the delta-v cost direction has a negative slope.
- Delta-v direction check: minimum 3.345 km/s maps to 1.0; maximum 11.852 km/s maps to 0.016986.
- Pareto: 68 frontier members; a sample of 160 candidates produced **0** dominance violations.
- Monte Carlo: same seed → identical top-10 frequencies; different seed → different frequencies; frequencies sum to 1.0.
- Scores are labelled as relative ordering within one population, not mission feasibility.

### Frozen baseline and integrity

- Snapshot `e2863279…` preserves NHATS v1.3 parameters (dv 12, dur 450, stay 8, launch 2020–2045), 7,234 records, 7,228 eligible, 6 excluded, 0 duplicates.
- Snapshot reproduction recomputed the stored checksum and returned `identical: true`.
- No baseline value was changed to make a test pass. Research experiments read the stored snapshot.

### Experiments

| Experiment | Status | Verification |
|---|---|---|
| E1 | Frozen | Served from the recorded bundle; never recomputed |
| E2 | Computed | Weight sensitivity from stored outputs |
| E3 | Computed | Monte Carlo from stored outputs |
| E4 | Computed | Pareto and ranking from stored outputs |
| E5 | Not available | Requires two populations; reported honestly |
| E6 | Computed | Alternative ranking methods |

---

## E. AI reliability report

The assistant is deterministic (`grounded-registry-v1`). It has no language model, so it cannot generate free text. It answers only from the catalogue, computation profile, registries and dataset records.

| Test | Before | After |
|---|---|---|
| "Tell me about 433 Eros" | Correct values | Correct values |
| "Compare 433 Eros and 101955 Bennu" | Returned only Eros | Returns both objects with a link to comparison |
| "Explain the formula D = 1329 / sqrt(p)…" | Returned unrelated asteroid 613291 | Returns the correct registry formula, variables and assumptions |
| "What is the diameter of Xyzzy 999?" | Returned asteroid 161999 | "No exact record for 999", no invented value |
| "Did NHATS contain 7,228 eligible candidates?" | Crashed (500) / misrouted | Reports 7,228 eligible candidates from the snapshot |
| "What will happen to Apophis in 2029?" | Treated "2029" as an object | Recognises (99942) Apophis and states that future-approach prediction is outside the platform |
| "Take me to the robustness lab" | Correct route | Correct route |
| Missing dataset on production | Honest "not loaded" | Honest "not loaded" |

The assistant never claims to have performed an unsupported calculation. Every answer carries its records and links. The one remaining cosmetic issue is a duplicated object entry in one production comparison response; a deduplication fix is included in the final build.

---

## F. Backend and API report

- Local smoke tests: 15 GET endpoints returned 200. Production: health, catalogue, compute, intelligence and download endpoints returned 200.
- Pagination: pages 1 and 2 of 25 items had **zero overlap**; 43,552 objects across 1,743 pages.
- Invalid object → 404. Bad weights → 422. Unknown criterion → 422. Oversized question → 422. Invalid mode → 422.
- Concurrent load: 8 simultaneous ranking requests all returned 200 in 26 s total (about 3.25 s each, CPU-bound).
- Latencies: catalogue search 93–278 ms; methodology 1.2 s; data audit 0.5 s; ranking about 3.2 s; experiment reads 5–17 ms.
- Frontend values match backend responses. No feature was found displaying hardcoded scientific results.
- SQL-injection and XSS probes returned normal JSON with no error leakage. Path traversal on object and snapshot identifiers returned 404.
- No secrets or credentials appear in API responses or client bundles.

---

## G. Responsive and accessibility report

Viewports tested: 390×844 (mobile), 768×1024 (tablet), desktop.

- No horizontal overflow on Home, Catalogue, Mission Lab, Compare, Research Studio, Themes, Downloads or Learn after the Downloads fix.
- Navigation, cards, tables and charts remain usable at 390 px.
- **Themes:** all **100** applied; all **100** produced a unique theme id and unique colour signature. Body-text contrast minimum **10.31:1** (WCAG AA requires 4.5:1). No duplicate or near-identical themes were detected.
- **Labels:** 0 unnamed buttons, 0 unlabeled inputs and 0 images without `alt` on the pages checked.
- One `<h1>` per page; language set to `en`; keyboard focus uses a visible outline.
- **Unresolved (low):** no skip-to-content link; no screen-reader session or automated axe/contrast audit of every token on every page.

---

## H. Performance report

| Route | DOMContentLoaded | Load | Network idle (wall) | Transfer (cached) |
|---|---|---|---|---|
| `/` | 509 ms | 510 ms | 1.7 s | 9 KB |
| `/catalog` | 582 ms | 584 ms | 2.5 s | 9 KB |
| `/mission-lab` | 613 ms | 614 ms | 3.6 s | 51 KB |
| `/learn?object=433` | 122 ms | 125 ms | 1.3 s | 14 KB |
| `/research-studio` | 577 ms | 579 ms | 2.6 s | 15 KB |

Bundle: 1.95 MB JavaScript, 42.6 KB CSS. The main bundle exceeds Vite's 500 KB warning threshold; code-splitting is recommended but did not cause a functional failure. No memory leak, crash or unhandled exception appeared during repeated navigation. Ranking is the slowest operation (about 3.2 s for 7,228 candidates) and is correctly shown as a loading state.

---

## I. Security report

**Repaired:**

- Added `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy` and `Permissions-Policy`. Verified on local and production.
- CSP allows only self-hosted scripts, the Google Fonts stylesheet and font host, self/data/blob images. No inline script is used.

**Verified:**

- CORS is not wildcard; an untrusted origin receives no `Access-Control-Allow-Origin`.
- Search and assistant inputs are parameterised and rendered as text by React; XSS probes were not reflected as markup.
- API errors do not expose stack traces, SQL or filesystem paths.
- The platform has no accounts and no private user data, so cross-user isolation is not applicable. All write endpoints create analysis artefacts; there is no delete-user-data path.

**Residual risk (low):**

- No authentication or per-client rate limiting. This is a public, read-mostly research tool; abuse would consume CPU on ranking/Monte Carlo. A reverse-proxy rate limit is recommended before high-traffic public launch.
- HSTS is left to the hosting proxy (Render terminates TLS).

---

## J. Defect register

| ID | Feature | Description | Severity | Root cause | Fix | Retest |
|---|---|---|---|---|---|---|
| F-01 | Home, Downloads | Reported "0 ranked candidates" with a loaded dataset | Medium | Read non-existent `counts.ranked` / `counts.total` | Use `counts.eligible` | Shows 7,228 locally |
| F-02 | Calculation registry | Diameter node named after H-albedo but showing published value | Medium | One node served both sources | Renamed to "Diameter: published value or H-albedo estimate" | Assistant and tree label correct |
| F-03 | Intelligence | Formula question returned an unrelated asteroid | High | Any integer parsed as an object; fuzzy substring lookup | Formula detection; exact-only resolution; 3–7 digit standalone rule | Returns the formula |
| F-04 | Intelligence | Comparison ignored the second object | High | No comparison intent | Added two-object comparison with evidence | Both objects returned |
| F-05 | Intelligence | Dataset-count question crashed | High | `Snapshot.snapshot_uid` does not exist | Use `snapshot.uid` and dataset metadata | 7,228 reported |
| F-06 | Downloads | Horizontal overflow on mobile/tablet | Medium | Grid item could not shrink; long citation lines | `min-w-0` and wrapping `<pre>` | 390 px scroll width 375 |
| F-07 | Catalogue search | "Eros" ranked Anteros first | Medium | Substring match sorted by semi-major axis | Exact-match relevance ordering | 433 first |
| F-08 | HTTP responses | Missing security headers | Medium | No header middleware | Added CSP and standard headers | Present locally and in production |
| F-09 | Intelligence | Raw space in API citation link | Low | Unencoded designation | URL-encode designation | Encoded link |
| F-10 | Intelligence | Duplicate object in comparison list | Low | Name token resolved to the same object | De-duplicate by designation | Regression test added |

All critical, high and medium defects are fixed. Two low-severity items (F-09, F-10) are fixed in the final build. Unresolved low items are listed under limitations.

---

## K. Automated test results

- **Backend:** 232 passed, 0 failed, 0 skipped, 1 deprecation warning, 86 s.
- New regression tests: formula routing, two-object comparison, partial-number rejection, dataset count, exact-name search ordering.
- **Frontend:** `tsc --noEmit` clean; production build succeeds (1.95 MB JS, 42.6 KB CSS).
- **Browser:** all 25 routes load with an H1 and 0 console errors; 15 interaction and export checks; 100/100 themes exercised; mobile and tablet overflow sweep; export files validated by content type and file signature.
- Existing tests were not deleted or weakened.

---

## L. Production deployment verification

- Repository `main` now contains the repaired build and the security middleware. The temporary deployment workflow deleted itself after the push.
- Production `GET /api/health` returns `app: KHAGOLANVESH`, software 1.0.0.
- Production serves the catalogue (43,552 objects) and search returns (433) Eros first.
- Production computation profile for 433 returns 200 with the corrected diameter label.
- Production assistant returns the corrected comparison, formula and missing-object answers.
- Security headers are present on production responses.
- Production data status: `has_data: false`. The NHATS mission dataset is **not** present, so ranking, Monte Carlo, experiments and manuscript generation were not re-run there. They are verified on the local deployment with the frozen snapshot.
- The deployed build is the audited build, not an earlier development build.

---

## M. Remaining limitations

1. **Production has no NHATS snapshot.** The instance stores SQLite on ephemeral storage; without a completed acquisition or a hosted database, mission-ranking journeys are unavailable. The UI states this. A catalogue refresh can also make an identifier briefly unresolved while the new snapshot is written; normal resolution returns when the ingestion completes.
2. **E5 cannot run** without two complete acquisitions in one instance; it reports itself unavailable.
3. **The assistant is deterministic, not generative.** It cannot answer open-ended science questions outside its registries. This is documented in the interface and API metadata.
4. **No authentication or rate limiting.** The platform is public and read-mostly; add proxy-level limits before heavy public traffic.
5. **Accessibility is not fully certified.** No screen-reader session; contrast was checked for primary body text, not every semantic token; no skip link.
6. **Bundle size** exceeds the recommended warning threshold; code-splitting is advisable.
7. **PDF layout is plain** and not typeset for journal submission.
8. **Live tracker** depends on NASA NeoWs availability; a NASA API key raises its rate limit.
9. **Manual visual review** covered representative pages and all themes, not every page in every theme.

---

## N. Final readiness verdict

**READY WITH MINOR LIMITATIONS**

All critical, high and medium defects found in this audit were repaired and retested. The scientific pipeline is reproducible and independently validated. The deployed application serves the audited build with the repairs and security headers active. The remaining limitations are documented operational and low-severity usability items: production data persistence for NHATS, the deterministic assistant's scope, missing rate limiting, and incomplete formal accessibility certification.

Evidence for this verdict: 232 passing backend tests, a clean frontend type-check and build, independent numerical matches, 100/100 themes with a minimum body-text contrast of 10.31:1, clean mobile/tablet layouts, validated export files, reproducible snapshots, and a production deployment that returns the corrected values and headers.
