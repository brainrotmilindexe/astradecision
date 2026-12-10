# Phase V — Bug-fix report

## Scope of the audit

Reviewed: all 19 existing routes, the new entry routes, the theme files,
`AppContext`, `Shell`, the research studio client, the computation and
knowledge endpoints, and the test suite. Checked in a browser: homepage, theme
gallery, knowledge tree (expand, select, formula, source), unified search,
theme switching, mobile-width homepage.

Not covered: every one of the 100 themes on every page, every saved scenario,
every export type, and full end-to-end runs against production. Those are
listed as untested, not as passing.

## Bugs and defects fixed in this phase

1. **Search ignored the page that displays a concept.**
   Searching "eccentricity" returned the explanation but not the page where the
   term is shown. Search now maps a matched concept to its documented page, so
   the result set includes "Knowledge tree". Verified by request and in the UI.

2. **"Pareto" did not find the Pareto experiment.**
   Experiment E4 had no "pareto" alias, so the unified search missed the
   experiment that studies trade-offs. Aliases added. Search now returns the
   concept, experiment E4, the trade-offs page and the knowledge tree.

3. **Theme selector showed a stale contract.**
   The old selector expected a `preview` object and a `tagline` field. The new
   theme registry exposes real tokens. The selector was rebuilt on tokens, with
   previous, next, random, gallery link and automatic toggle.

4. **Header search sent every query to the asteroid list.**
   It now routes to unified search, which covers asteroids and concepts.

5. **The application root redirected to `/overview`.**
   The root now serves the welcome page. `/overview` still works, and unknown
   paths return to the welcome page.

6. **Tree tests used an invalid mapping helper.**
   The helper yielded `(node, path)` tuples and the test converted them with
   `dict()`, which raises on unhashable nodes. Corrected to key by node id. This
   was a test defect, not a product defect.

7. **Search results had no minimum-length error path in the UI.**
   The API rejects queries shorter than two characters. The page now shows a
   clear empty state instead of an error.

8. **Existing users kept a broken theme preference.**
   A stored palette of "solar", "ocean" or "martian" is no longer a valid
   identifier, but the manager still reported "manual preference active". The
   three original palettes now migrate to named themes in the 100-theme library
   (Solar to Warm Atlas Night, Ocean to Deep Field Night, Martian to Mineral
   Field Dusk), and a manual mode with no usable theme falls back to automatic
   selection.

## Defects found and not fixed

- The local development database can report `has_data` with zero ranked
  candidates and show "Cached · 12d ago". This is a data-state display issue in
  the existing status chip, not introduced here. It is recorded, not hidden.
- The journal PDF remains a plain-text layout with no embedded figures. This is
  a Phase IV limitation.
- Typography varies per family through CSS variables, but Tailwind utility
  classes can still override a family font in a few components. The main text,
  headings and metric values follow the theme.

## Honest summary

Eight defects were found and fixed. The audit was targeted, not exhaustive. No
claim is made that all bugs are gone.
