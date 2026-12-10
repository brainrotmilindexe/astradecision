# Known limitations

## Scientific

1. **No trajectory analysis.** The platform does not propagate orbits, compute
   transfer windows or design missions. Delta-v and duration come from JPL NHATS
   for the mission-target population only.
2. **No impact risk assessment.** PHA is a JPL classification based on size and
   orbit. It is not a probability, and this platform does not compute Palermo or
   Torino values.
3. **Diameter is missing for 97% of the catalogue.** 1,266 of 43,552 objects have
   a published diameter. Nothing is estimated to fill the gap.
4. **Osculating elements are epoch-dependent.** The epoch is shown with the
   values; no epoch conversion is offered.
5. **Mean orbital speed is a circular approximation** and is labelled as such.
6. **Group boundaries are conventions.** 71 objects sit close enough to a limit
   that the published class and the derived group disagree. Both are shown.
7. **38 catalogue objects have a > 10 AU** (up to 353.8 AU). They are returned by
   JPL's near-Earth filter but are near-parabolic. They are retained as published
   and counted, not removed.
8. **The mission-target ranking is a shortlisting tool.** The research package
   shows that the top 10 changes materially with the weight vector and that no
   candidate is highly robust. A high rank is not a statement of mission
   feasibility.

## Data

9. **Snapshot, not a live feed.** The catalogue reflects the retrieval time shown
   on the page. New objects appear only after a refresh.
10. **One source per domain.** SBDB for the catalogue, NHATS for mission targets.
    Cross-source reconciliation beyond exact designation matching is not done.
11. **No automatic refresh schedule.** Refresh is manual (`POST
    /api/catalog/refresh`) or on first boot of an empty instance.
12. **Raw payloads are kept on disk.** If the disk is lost, the snapshot can be
    rebuilt only by re-downloading from JPL.

## Engineering

13. **Single writer (SQLite).** Concurrent ingests are prevented by a lock, but
    heavy write load would need PostgreSQL.
14. **Bundle size.** The SPA ships as one 1.8 MB chunk (490 kB gzip), mostly
    three.js. No code splitting yet.
15. **No automated end-to-end tests.** Browser checks were manual.
16. **No accessibility audit.** Contrast, focus order and screen-reader output
    have not been formally verified.
17. **Search is `ILIKE`-based.** It is fast at 43k rows but will need a full-text
    index at a much larger scale.
18. **Free hosting sleeps.** The first request after inactivity pays a 30–60 s
    cold start on the Render free plan.

## Deliberately out of scope

- User accounts, saved searches and multi-user state.
- Mission design, cost modelling, launch-vehicle constraints.
- Physical characterisation (spectral type, rotation, composition) beyond the
  fields SBDB publishes.
- Any claim that a catalogue object is a viable mission target.

## Phase VII update (2026-12-10)

- Browser checks covered all 25 routes, 100 themes, contrast and mobile
  overflow. They are still not a committed Playwright suite; items 15 and
  16 above are read with that qualification.
- The public instance serves the full 43,552-object catalogue but no NHATS
  population. Mission workspaces need an acquisition.
- SQLite is ephemeral when the host has no persistent disk. Set
  `DATABASE_URL` to keep research records across replacement.
