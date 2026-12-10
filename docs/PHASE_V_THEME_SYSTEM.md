# Phase V — The 100-theme visual system

## What a theme is

`frontend/src/theme/themes.ts` defines a theme as a complete design system:

- background and three surface layers, plus a hover layer;
- text, muted and faint levels;
- accent, second accent and third accent;
- success, warning, error and info colours;
- a five-colour chart palette;
- display, body and monospace type stacks;
- corner radius and depth (shadow).

The registry throws an error if it does not contain exactly 100 themes. The
build would fail rather than ship a short library.

## How the 100 are organised

Twenty documented visual families, each with its own typography, radius, depth
and material character:

1. Editorial Observatory 2. Deep Field 3. Instrument Panel 4. Quiet Journal
5. Mission Control 1968 6. Technical Blueprint 7. Monochrome Lab 8. Warm Atlas
9. Precision Works 10. Star Cartography 11. Museum Hall 12. Data Studio
13. Hangar 14. Geometry Lab 15. Digital Bench 16. Satellite Operations
17. Archive Room 18. European Review 19. Scientific Terminal 20. Mineral Field

Each family has five light models: Paper, Studio, Dusk, Night and Signal. They
change the light model (two light, three dark), surface lift, accent hue and
contrast level. That gives 50 light and 50 dark themes, and 100 unique names
such as "Star Cartography Signal" or "Quiet Journal Paper".

Within a family, the typography, radius and depth stay constant; the light
model and hue change. Across families, typography, geometry and material
change. This is a designed system, not 100 random palettes.

## Application and performance

- A theme is a token set, not a CSS file. The selected theme writes about 35
  custom properties once. There are no 100 stylesheets to download.
- `applyTheme` is the only function that touches the document theme. It also
  sets `color-scheme`, the `dark` class and `data-theme`.
- Typography is wired through `--font-display`, `--font-body` and `--font-mono`
  in `index.css`, with fallbacks to the original stacks.
- No theme changes markup, data, calculations or saved preferences in the
  research store.

## Automatic selection

- A fresh session takes the next theme in the fixed order.
- The last 12 themes are skipped, so a user does not see a repeat.
- Selection is deterministic and fair, not random.
- The Web Locks API prevents two tabs from taking the same slot where supported.
- If a user saves a theme, it is stored as a preference and respected in later
  sessions until automatic selection is turned back on.
- Every stored identifier is validated; a corrupt value falls back to a valid
  theme.

## User controls

Header control: current theme, previous, next, random (excluding recent),
"Browse all 100 themes", automatic on/off.
Gallery: search, filter by family, filter by light or dark, recent-only filter,
live preview cards drawn with the theme's real tokens, "save this theme".

## Contrast and readability

Text levels are chosen per light model: dark themes use 93–98% text lightness on
6–19% backgrounds; light themes use 15–18% text on 92–96% backgrounds. Muted and
faint levels are raised for light themes so labels stay legible. Chart colours
come from the theme's documented accent set. These values were chosen for
contrast; no formal WCAG audit tool was run for all 100 themes (see the
accessibility report).

## Testing scope

Checked in the browser: homepage in a light theme, gallery, knowledge tree and
search in a dark theme, theme switch applied live to all tokens, mobile-width
layout of the homepage. Not checked visually: all 100 themes on all pages. The
token contract is identical for every theme, so a missing page style would
affect all themes equally, but that is an argument, not a test.
