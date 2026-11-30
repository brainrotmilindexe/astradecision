/** The three AstraDecision visual themes.
 *
 *  Colours live in `index.css` as custom properties keyed by `data-theme`, so a
 *  palette change is a one-place edit. This module only carries the identity
 *  (id, name, order) and a few preview swatches for the selector.
 */

export type ThemeId = "solar" | "ocean" | "martian";

export interface ThemeDefinition {
  id: ThemeId;
  name: string;
  tagline: string;
  /** Swatches used only by the selector preview. */
  preview: { background: string; surface: string; accent: string; accent2: string; text: string };
}

export const THEME_ORDER: ThemeId[] = ["solar", "ocean", "martian"];

export const DEFAULT_THEME: ThemeId = "solar";

export const THEMES: ThemeDefinition[] = [
  {
    id: "solar",
    name: "Solar Observatory",
    tagline: "Warm metallic scientific observatory",
    preview: {
      background: "#171C24",
      surface: "#252E39",
      accent: "#C66B43",
      accent2: "#D6AA62",
      text: "#F5F1E8",
    },
  },
  {
    id: "ocean",
    name: "Deep Ocean",
    tagline: "Atmospheric deep-ocean intelligence",
    preview: {
      background: "#071F2A",
      surface: "#103640",
      accent: "#55A99A",
      accent2: "#B6C6A8",
      text: "#E8EDE5",
    },
  },
  {
    id: "martian",
    name: "Martian Frontier",
    tagline: "Dramatic planetary exploration",
    preview: {
      background: "#201817",
      surface: "#352521",
      accent: "#C46D4E",
      accent2: "#DB956B",
      text: "#F1E5D8",
    },
  },
];

export const THEME_BY_ID: Record<ThemeId, ThemeDefinition> = THEMES.reduce(
  (acc, theme) => ({ ...acc, [theme.id]: theme }),
  {} as Record<ThemeId, ThemeDefinition>,
);

export function isThemeId(value: unknown): value is ThemeId {
  return value === "solar" || value === "ocean" || value === "martian";
}

export function themeLabel(id: ThemeId): string {
  return THEME_BY_ID[id]?.name ?? "Solar Observatory";
}
