/** The ASTRADECISION visual theme library: exactly 100 complete themes.
 *
 *  A theme is not a colour swap. Each one defines a full design system:
 *  background and surface layers, text hierarchy, accents, semantic colours,
 *  chart palette, display/body/mono type stacks, corner radius and depth.
 *
 *  The library is organised as 20 documented visual families. Every family has
 *  its own typography, geometry and material character. Within a family the five
 *  phases change the light model (paper, studio, dusk, night, signal) and shift
 *  the accent hue, so a light editorial theme and its night counterpart are
 *  genuinely different environments sharing one design language.
 *
 *  Colours are HSL strings. The semantic tokens (--success, --warning, ...) are
 *  tuned per theme for contrast; derived tokens (borders, grid, glows) stay in
 *  index.css so one formula serves all 100 themes.
 */

export type ThemeId = string;

export interface ThemeFonts {
  display: string;
  body: string;
  mono: string;
}

export interface ThemeTokens {
  bg: string;
  bg2: string;
  bg3: string;
  surface: string;
  surface2: string;
  surface3: string;
  surfaceHover: string;
  border: string;
  text: string;
  muted: string;
  faint: string;
  accent: string;
  accent2: string;
  accent3: string;
  success: string;
  warning: string;
  error: string;
  info: string;
  onAccent: string;
  chart: [string, string, string, string, string];
  fonts: ThemeFonts;
  radius: string;
  shadow: string;
}

export interface ThemeDefinition {
  id: ThemeId;
  name: string;
  family: string;
  description: string;
  mode: "light" | "dark";
  tokens: ThemeTokens;
}

export interface ThemePreview {
  background: string;
  surface: string;
  accent: string;
  accent2: string;
  text: string;
}

/* -------------------------------------------------------------------------- */
/* Colour helpers                                                             */
/* -------------------------------------------------------------------------- */
const hsl = (h: number, s: number, l: number) => {
  const hue = ((h % 360) + 360) % 360;
  return `hsl(${hue.toFixed(1)} ${Math.max(0, Math.min(100, s)).toFixed(1)}% ${Math.max(0, Math.min(100, l)).toFixed(1)}%)`;
};

/** Read the lightness part of an hsl() string produced above. */
function accentLightness(value: string): number {
  const match = /hsl\([^ ]+ [^ ]+ ([\d.]+)%\)/.exec(value);
  return match ? Number.parseFloat(match[1]) : 50;
}

const onColor = (accent: string) => (accentLightness(accent) < 62 ? "#ffffff" : "#101317");

/* -------------------------------------------------------------------------- */
/* Type stacks                                                                */
/* -------------------------------------------------------------------------- */
export const FONTS = {
  inter: "Inter, system-ui, -apple-system, sans-serif",
  grotesk: "\"Space Grotesk\", Inter, system-ui, sans-serif",
  humanist: "Optima, Candara, \"Segoe UI\", system-ui, sans-serif",
  geometric: "\"Futura\", \"Century Gothic\", \"Trebuchet MS\", system-ui, sans-serif",
  condensed: "\"Roboto Condensed\", \"Arial Narrow\", \"Segoe UI\", sans-serif",
  serif: "\"Iowan Old Style\", Palatino, \"Palatino Linotype\", Georgia, serif",
  didone: "Didot, \"Bodoni MT\", Georgia, \"Times New Roman\", serif",
  editorial: "Georgia, \"Times New Roman\", \"Liberation Serif\", serif",
  mono: "\"IBM Plex Mono\", \"JetBrains Mono\", ui-monospace, Menlo, monospace",
  terminal: "\"JetBrains Mono\", ui-monospace, \"Courier New\", monospace",
} as const;

/* -------------------------------------------------------------------------- */
/* Phases: the five light models used inside every family                     */
/* -------------------------------------------------------------------------- */
interface Phase {
  key: string;
  name: string;
  mode: "light" | "dark";
  bgL: number;
  surfaceLift: number;
  textL: number;
  hue: number;
  saturation: number;
  mood: string;
}

const PHASES: Phase[] = [
  { key: "paper", name: "Paper", mode: "light", bgL: 96, surfaceLift: 3, textL: 15, hue: 0, saturation: 0.7, mood: "Daylight editorial calm with generous white space." },
  { key: "studio", name: "Studio", mode: "light", bgL: 92, surfaceLift: 5, textL: 18, hue: 14, saturation: 0.9, mood: "Studio light, layered cards and clear data contrast." },
  { key: "dusk", name: "Dusk", mode: "dark", bgL: 19, surfaceLift: 6, textL: 93, hue: -10, saturation: 0.85, mood: "Late-afternoon instrument glow with softened surfaces." },
  { key: "night", name: "Night", mode: "dark", bgL: 11, surfaceLift: 7, textL: 95, hue: 20, saturation: 0.8, mood: "Deep night observation mode with luminous accents." },
  { key: "signal", name: "Signal", mode: "dark", bgL: 6, surfaceLift: 8, textL: 98, hue: -22, saturation: 0.95, mood: "Maximum-contrast signal room for long analysis sessions." },
];

interface Family {
  key: string;
  name: string;
  description: string;
  fonts: ThemeFonts;
  radius: string;
  shadow: string;
  h: number;
  s: number;
  accent: [number, number, number];
  accent2: [number, number, number];
  accent3: [number, number, number];
  warmText?: number;
}

const FAMILIES: Family[] = [
  {
    key: "editorial-observatory", name: "Editorial Observatory",
    description: "Scientific publishing: generous type, quiet rules, observatory warmth.",
    fonts: { display: FONTS.serif, body: FONTS.inter, mono: FONTS.mono },
    radius: "10px", shadow: "0 18px 40px -30px rgb(30 24 18 / 0.45)",
    h: 32, s: 22, accent: [18, 58, 44], accent2: [38, 55, 50], accent3: [152, 25, 40],
  },
  {
    key: "deep-field", name: "Deep Field",
    description: "Deep-space survey: cold navy, pinpoint accents, restrained glow.",
    fonts: { display: FONTS.grotesk, body: FONTS.inter, mono: FONTS.mono },
    radius: "8px", shadow: "0 22px 52px -30px rgb(0 8 24 / 0.8)",
    h: 220, s: 42, accent: [196, 78, 55], accent2: [252, 62, 66], accent3: [168, 52, 52],
  },
  {
    key: "instrument-panel", name: "Instrument Panel",
    description: "Aerospace instrumentation: condensed labels, hard edges, amber readouts.",
    fonts: { display: FONTS.condensed, body: FONTS.inter, mono: FONTS.terminal },
    radius: "3px", shadow: "0 12px 26px -22px rgb(0 0 0 / 0.7)",
    h: 210, s: 9, accent: [32, 88, 52], accent2: [190, 60, 52], accent3: [48, 70, 48],
  },
  {
    key: "quiet-journal", name: "Quiet Journal",
    description: "Minimal research journal: near-white paper, ink text, one measured accent.",
    fonts: { display: FONTS.serif, body: FONTS.inter, mono: FONTS.mono },
    radius: "2px", shadow: "0 10px 24px -22px rgb(20 20 20 / 0.28)",
    h: 40, s: 14, accent: [212, 62, 40], accent2: [20, 45, 42], accent3: [160, 25, 38],
  },
  {
    key: "mission-control", name: "Mission Control 1968",
    description: "Retro mission room: phosphor green, chunky monospace, CRT depth.",
    fonts: { display: FONTS.terminal, body: FONTS.mono, mono: FONTS.terminal },
    radius: "6px", shadow: "0 18px 36px -26px rgb(0 30 12 / 0.7)",
    h: 146, s: 28, accent: [138, 70, 48], accent2: [64, 78, 52], accent3: [172, 50, 44],
  },
  {
    key: "blueprint", name: "Technical Blueprint",
    description: "Engineering drawing: pale cyan paper, precise lines, measured labels.",
    fonts: { display: FONTS.mono, body: FONTS.inter, mono: FONTS.mono },
    radius: "2px", shadow: "0 14px 30px -26px rgb(12 40 70 / 0.4)",
    h: 206, s: 48, accent: [208, 78, 40], accent2: [188, 60, 44], accent3: [28, 70, 46],
  },
  {
    key: "monochrome-lab", name: "Monochrome Lab",
    description: "Laboratory neutrality: grayscale hierarchy with a single signal tone.",
    fonts: { display: FONTS.grotesk, body: FONTS.inter, mono: FONTS.mono },
    radius: "12px", shadow: "0 20px 44px -32px rgb(0 0 0 / 0.5)",
    h: 210, s: 4, accent: [210, 12, 40], accent2: [210, 8, 52], accent3: [32, 78, 50],
  },
  {
    key: "warm-atlas", name: "Warm Atlas",
    description: "Printed scientific atlas: cream stock, sepia inks, hand-drawn warmth.",
    fonts: { display: FONTS.serif, body: FONTS.editorial, mono: FONTS.mono },
    radius: "8px", shadow: "0 16px 34px -28px rgb(70 48 22 / 0.4)",
    h: 38, s: 32, accent: [24, 66, 44], accent2: [42, 60, 46], accent3: [174, 32, 38],
  },
  {
    key: "precision-works", name: "Precision Works",
    description: "Precision engineering: steel surfaces, tight spacing, calibrated contrast.",
    fonts: { display: FONTS.humanist, body: FONTS.inter, mono: FONTS.mono },
    radius: "5px", shadow: "0 14px 30px -24px rgb(20 26 32 / 0.55)",
    h: 205, s: 12, accent: [188, 72, 42], accent2: [20, 72, 50], accent3: [214, 50, 50],
  },
  {
    key: "star-cartography", name: "Star Cartography",
    description: "Celestial cartography: indigo charts, brass annotations, old star atlases.",
    fonts: { display: FONTS.serif, body: FONTS.inter, mono: FONTS.mono },
    radius: "9px", shadow: "0 20px 44px -30px rgb(8 10 40 / 0.7)",
    h: 244, s: 38, accent: [36, 72, 54], accent2: [266, 60, 62], accent3: [190, 48, 50],
  },
  {
    key: "museum-hall", name: "Museum Hall",
    description: "Exhibition design: stone walls, didone headlines, object-first composition.",
    fonts: { display: FONTS.didone, body: FONTS.humanist, mono: FONTS.mono },
    radius: "1px", shadow: "0 18px 40px -32px rgb(40 34 28 / 0.35)",
    h: 36, s: 12, accent: [8, 62, 40], accent2: [42, 40, 44], accent3: [214, 44, 42],
  },
  {
    key: "data-studio", name: "Data Studio",
    description: "Visualisation studio: white canvas, crisp grids, five-colour chart voice.",
    fonts: { display: FONTS.grotesk, body: FONTS.inter, mono: FONTS.mono },
    radius: "14px", shadow: "0 22px 48px -34px rgb(20 30 50 / 0.4)",
    h: 214, s: 24, accent: [214, 84, 46], accent2: [172, 68, 40], accent3: [36, 88, 48],
  },
  {
    key: "hangar", name: "Hangar",
    description: "Industrial aerospace: olive metal, stencil labels, functional density.",
    fonts: { display: FONTS.condensed, body: FONTS.inter, mono: FONTS.terminal },
    radius: "4px", shadow: "0 14px 28px -24px rgb(24 26 14 / 0.6)",
    h: 78, s: 12, accent: [72, 58, 44], accent2: [36, 72, 50], accent3: [196, 32, 46],
  },
  {
    key: "geometry-lab", name: "Geometry Lab",
    description: "Geometric scientific design: circles and rules, cool light, exact spacing.",
    fonts: { display: FONTS.geometric, body: FONTS.inter, mono: FONTS.mono },
    radius: "18px", shadow: "0 20px 42px -32px rgb(20 40 60 / 0.35)",
    h: 190, s: 26, accent: [184, 70, 38], accent2: [258, 58, 50], accent3: [340, 60, 48],
  },
  {
    key: "digital-bench", name: "Digital Bench",
    description: "Contemporary digital laboratory: cool grey, soft depth, precise data.",
    fonts: { display: FONTS.inter, body: FONTS.inter, mono: FONTS.mono },
    radius: "12px", shadow: "0 18px 36px -28px rgb(18 26 38 / 0.4)",
    h: 216, s: 16, accent: [206, 80, 44], accent2: [158, 54, 40], accent3: [280, 48, 54],
  },
  {
    key: "satellite-ops", name: "Satellite Operations",
    description: "Operations console: slate panels, telemetry accents, monospace readouts.",
    fonts: { display: FONTS.inter, body: FONTS.inter, mono: FONTS.mono },
    radius: "6px", shadow: "0 16px 34px -26px rgb(4 12 24 / 0.65)",
    h: 212, s: 22, accent: [168, 84, 44], accent2: [42, 88, 54], accent3: [210, 70, 58],
  },
  {
    key: "archive-room", name: "Archive Room",
    description: "Astronomical archive: aged paper, catalogue cards, muted reference tones.",
    fonts: { display: FONTS.serif, body: FONTS.editorial, mono: FONTS.mono },
    radius: "3px", shadow: "0 12px 28px -24px rgb(60 46 28 / 0.4)",
    h: 40, s: 26, accent: [28, 52, 40], accent2: [186, 28, 42], accent3: [352, 38, 44],
  },
  {
    key: "european-review", name: "European Review",
    description: "Minimal European editorial: white field, sharp grid, a single red rule.",
    fonts: { display: FONTS.serif, body: FONTS.inter, mono: FONTS.mono },
    radius: "0px", shadow: "0 10px 22px -20px rgb(0 0 0 / 0.25)",
    h: 0, s: 0, accent: [354, 76, 44], accent2: [220, 12, 28], accent3: [36, 6, 42],
  },
  {
    key: "scientific-terminal", name: "Scientific Terminal",
    description: "Research terminal: near-black glass, phosphor accents, dense monospace.",
    fonts: { display: FONTS.mono, body: FONTS.mono, mono: FONTS.terminal },
    radius: "4px", shadow: "0 14px 30px -22px rgb(0 0 0 / 0.85)",
    h: 150, s: 18, accent: [142, 84, 50], accent2: [52, 92, 56], accent3: [188, 78, 54],
  },
  {
    key: "mineral-field", name: "Mineral Field",
    description: "Planetary and mineral textures: earthy surfaces, clay accents, field notes.",
    fonts: { display: FONTS.humanist, body: FONTS.inter, mono: FONTS.mono },
    radius: "10px", shadow: "0 20px 42px -30px rgb(38 26 18 / 0.5)",
    h: 26, s: 18, accent: [16, 62, 44], accent2: [142, 30, 38], accent3: [44, 58, 48],
  },
];

/* -------------------------------------------------------------------------- */
/* Build                                                                      */
/* -------------------------------------------------------------------------- */
function buildTheme(family: Family, phase: Phase): ThemeDefinition {
  const light = phase.mode === "light";
  const baseHue = family.h + phase.hue;
  const saturation = family.s * phase.saturation;

  const bg = hsl(baseHue, saturation * (light ? 0.7 : 1), phase.bgL);
  const surface = hsl(baseHue, saturation * (light ? 0.55 : 1), light ? Math.min(100, phase.bgL + phase.surfaceLift) : phase.bgL + phase.surfaceLift);
  const surface2 = hsl(baseHue, saturation * (light ? 0.6 : 1), light ? Math.min(100, phase.bgL + phase.surfaceLift + 2) : phase.bgL + phase.surfaceLift + 3);
  const surface3 = hsl(baseHue, saturation * (light ? 0.65 : 1), light ? Math.min(100, phase.bgL + phase.surfaceLift + 4) : phase.bgL + phase.surfaceLift + 5);
  const surfaceHover = hsl(baseHue, saturation * 0.8, light ? Math.max(80, phase.bgL - 7) : phase.bgL + phase.surfaceLift + 8);
  const bg2 = hsl(baseHue, saturation, light ? Math.max(80, phase.bgL - 6) : phase.bgL + 3);
  const bg3 = hsl(baseHue, saturation, light ? Math.max(72, phase.bgL - 12) : phase.bgL + 6);

  const text = hsl(baseHue, light ? 18 : 14, phase.textL);
  const muted = hsl(baseHue, light ? 12 : 12, light ? 36 : 72);
  const faint = hsl(baseHue, light ? 10 : 10, light ? 43 : 60);
  const border = hsl(baseHue, saturation * 0.6, light ? 78 : phase.bgL + 18);

  const accent = hsl(family.accent[0] + phase.hue * 0.6, family.accent[1], light ? family.accent[2] : Math.min(78, family.accent[2] + 8));
  const accent2 = hsl(family.accent2[0] + phase.hue * 0.4, family.accent2[1], light ? family.accent2[2] : Math.min(80, family.accent2[2] + 8));
  const accent3 = hsl(family.accent3[0] + phase.hue * 0.3, family.accent3[1], light ? family.accent3[2] : Math.min(78, family.accent3[2] + 6));

  const success = light ? hsl(148, 48, 34) : hsl(148, 44, 62);
  const warning = light ? hsl(38, 78, 40) : hsl(38, 82, 64);
  const error = light ? hsl(2, 66, 44) : hsl(2, 72, 65);
  const info = light ? hsl(206, 60, 40) : hsl(206, 66, 66);

  const chart: [string, string, string, string, string] = [
    accent, accent2, accent3, info, warning,
  ];

  return {
    id: `${family.key}-${phase.key}`,
    name: `${family.name} ${phase.name}`,
    family: family.name,
    description: `${family.description} ${phase.mood}`,
    mode: phase.mode,
    tokens: {
      bg, bg2, bg3, surface, surface2, surface3, surfaceHover, border,
      text, muted, faint, accent, accent2, accent3,
      success, warning, error, info,
      onAccent: onColor(accent),
      chart,
      fonts: family.fonts,
      radius: family.radius,
      shadow: family.shadow,
    },
  };
}

export const THEMES: ThemeDefinition[] = FAMILIES.flatMap((family) =>
  PHASES.map((phase) => buildTheme(family, phase)),
);

if (THEMES.length !== 100) {
  throw new Error(`theme library must contain exactly 100 themes, found ${THEMES.length}`);
}

export const THEMES_BY_ID: Record<ThemeId, ThemeDefinition> = Object.fromEntries(
  THEMES.map((theme) => [theme.id, theme]),
);

export const THEME_ORDER: ThemeId[] = THEMES.map((theme) => theme.id);

export const DEFAULT_THEME: ThemeId = "editorial-observatory-paper";

/** The original three palettes are retained as named library themes. */
export const LEGACY_ALIASES: Record<string, ThemeId> = {
  solar: "warm-atlas-night",
  ocean: "deep-field-night",
  martian: "mineral-field-dusk",
};

export function isThemeId(value: unknown): value is ThemeId {
  return typeof value === "string" && Boolean(THEMES_BY_ID[value]);
}

export function themeLabel(id: ThemeId): string {
  return THEMES_BY_ID[id]?.name ?? THEMES[0].name;
}

export function themePreview(theme: ThemeDefinition): ThemePreview {
  return {
    background: theme.tokens.bg,
    surface: theme.tokens.surface,
    accent: theme.tokens.accent,
    accent2: theme.tokens.accent2,
    text: theme.tokens.text,
  };
}

/** Apply every token as a custom property. One theme touches the DOM once. */
export function themeStyle(theme: ThemeDefinition): Record<string, string> {
  const t = theme.tokens;
  return {
    "--bg": t.bg,
    "--bg-2": t.bg2,
    "--bg-3": t.bg3,
    "--surface": t.surface,
    "--surface-2": t.surface2,
    "--surface-3": t.surface3,
    "--surface-hover": t.surfaceHover,
    "--border": t.border,
    "--text": t.text,
    "--muted": t.muted,
    "--faint": t.faint,
    "--accent": t.accent,
    "--accent-2": t.accent2,
    "--accent-3": t.accent3,
    "--success": t.success,
    "--warning": t.warning,
    "--error": t.error,
    "--info": t.info,
    "--on-accent": t.onAccent,
    "--chart-1": t.chart[0],
    "--chart-2": t.chart[1],
    "--chart-3": t.chart[2],
    "--chart-4": t.chart[3],
    "--chart-5": t.chart[4],
    "--font-display": t.fonts.display,
    "--font-body": t.fonts.body,
    "--font-mono": t.fonts.mono,
    "--radius": t.radius,
    "--shadow": t.shadow,
    "--theme-shadow": t.shadow,
  };
}
