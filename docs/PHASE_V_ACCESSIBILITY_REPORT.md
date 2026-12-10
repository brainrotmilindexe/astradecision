# Phase V — Accessibility report

## Implemented in this phase

- **Keyboard tree.** Every tree row is a button. Tab reaches it, Enter and Space
  open it, ArrowRight expands, ArrowLeft collapses. The expand control has an
  accessible name ("Expand Orbit" / "Collapse Orbit"). The tree exposes
  `role="tree"`, `role="treeitem"`, `aria-expanded`, `aria-selected` and
  `aria-level`.
- **Labels.** Every new input has a visible label or an `aria-label`
  ("Asteroid identifier", "Search within the knowledge tree", "Search the
  knowledge system", "Asteroid identifier").
- **State.** Theme cards use `aria-pressed`. The automatic-selection control is
  a switch with `aria-checked`. The header theme control is a dialog trigger
  with `aria-expanded`.
- **Escape and outside click.** The theme panel and explanation popovers close
  on Escape and on a click outside.
- **Focus.** Focus rings come from the existing `--focus-ring` token and remain
  visible in every theme.
- **Motion.** Theme cards use a small translate on hover only. No automatic
  animation was added to the tree or the gallery.
- **Structure.** New pages use one `h1` from the page header, ordered sections
  and a `main` landmark from the shell.
- **Mobile.** The tree is vertical at all widths. The theme gallery is one
  column on small screens, and the header theme panel is width-capped to the
  viewport.

## Known limitations

- The explanation popover is a dialog rendered in the flow of the page. It
  closes on Escape but does not trap focus, because it is not a modal and the
  page stays usable.
- The tree does not implement type-ahead or Up/Down arrow movement between
  rows. Tab moves between rows.
- Colour contrast was designed with lightness targets, not verified with an
  automated checker for all 100 themes. The light themes use darker text levels
  than the dark themes by design. A full automated contrast audit across 100
  themes is still needed.
- Charts keep their own accessible labels from earlier phases, but their
  colours now follow the theme; chart legibility across all 100 themes was not
  measured.
- No screen-reader session was run. The ARIA wiring is present but not
  validated with NVDA, JAWS or VoiceOver.

## Honest status

The new interface is keyboard operable and labelled. It is not certified
accessible. The remaining work is a contrast audit of all themes and a
screen-reader pass.
