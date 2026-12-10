/** Central theme manager: automatic rotation, manual overrides, application.
 *
 *  Rotation rules
 *  --------------
 *  * A browser tab session keeps the theme it was given (sessionStorage).
 *  * A genuinely new tab session takes the next theme from the 100-theme
 *    library and advances the shared counter (localStorage).
 *  * The recent list (12 themes) is skipped, so users do not see the same
 *    design twice in a row. This is a deterministic fair rotation, not random.
 *  * Manual selection is saved as the user's preference and is respected until
 *    the user resumes automatic selection.
 *  * Theme assignment happens under the Web Locks API when available so two
 *    tabs opening at once cannot take the same slot.
 *
 *  Every storage access is guarded: private mode, a full quota or disabled
 *  storage falls back to a valid theme instead of breaking the UI.
 */
import {
  DEFAULT_THEME,
  LEGACY_ALIASES,
  THEMES,
  THEMES_BY_ID,
  THEME_ORDER,
  isThemeId,
  themeStyle,
  type ThemeDefinition,
  type ThemeId,
} from "./themes";

const ACTIVE_KEY = "astradecision:theme:active"; // sessionStorage
const NEXT_INDEX_KEY = "astradecision:theme:next"; // localStorage
const MODE_KEY = "astradecision:theme:mode"; // localStorage: auto | manual
const MANUAL_KEY = "astradecision:theme:manual"; // localStorage
const RECENT_KEY = "astradecision:theme:recent"; // localStorage
const LOCK_NAME = "astradecision-theme-rotation";
const RECENT_LIMIT = 12;

export type ThemeMode = "auto" | "manual";

export interface ThemeState {
  theme: ThemeId;
  mode: ThemeMode;
}

function safeGet(storage: Storage | undefined, key: string): string | null {
  try {
    return storage?.getItem(key) ?? null;
  } catch {
    return null;
  }
}

function safeSet(storage: Storage | undefined, key: string, value: string): void {
  try {
    storage?.setItem(key, value);
  } catch {
    /* storage unavailable: the session simply keeps the in-memory theme */
  }
}

function safeRemove(storage: Storage | undefined, key: string): void {
  try {
    storage?.removeItem(key);
  } catch {
    /* ignore */
  }
}

function sessionStore(): Storage | undefined {
  try {
    return typeof window !== "undefined" ? window.sessionStorage : undefined;
  } catch {
    return undefined;
  }
}

function localStore(): Storage | undefined {
  try {
    return typeof window !== "undefined" ? window.localStorage : undefined;
  } catch {
    return undefined;
  }
}

function readRecent(): ThemeId[] {
  const raw = safeGet(localStore(), RECENT_KEY);
  if (!raw) return [];
  try {
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter(isThemeId).slice(-RECENT_LIMIT) : [];
  } catch {
    return [];
  }
}

function rememberRecent(theme: ThemeId): void {
  const recent = readRecent().filter((id) => id !== theme);
  recent.push(theme);
  safeSet(localStore(), RECENT_KEY, JSON.stringify(recent.slice(-RECENT_LIMIT)));
}

export function getRecentThemes(): ThemeId[] {
  return readRecent();
}

/** Apply a theme to the document. The only place that touches the DOM theme. */
export function applyTheme(theme: ThemeId): void {
  if (typeof document === "undefined") return;
  const definition = THEMES_BY_ID[theme] ?? THEMES_BY_ID[DEFAULT_THEME];
  const root = document.documentElement;
  for (const [name, value] of Object.entries(themeStyle(definition))) {
    root.style.setProperty(name, value);
  }
  root.dataset.theme = definition.id;
  root.classList.toggle("dark", definition.mode === "dark");
  root.style.colorScheme = definition.mode;
}

export function getThemeDefinition(theme: ThemeId): ThemeDefinition {
  return THEMES_BY_ID[theme] ?? THEMES[0];
}

/** Accept a current theme id, or migrate one of the three original palettes. */
function resolveStoredTheme(value: string | null): ThemeId | null {
  if (isThemeId(value)) return value;
  if (value && LEGACY_ALIASES[value]) return LEGACY_ALIASES[value];
  return null;
}

export function getActiveTheme(): ThemeId {
  const stored = safeGet(sessionStore(), ACTIVE_KEY);
  const resolved = resolveStoredTheme(stored);
  if (resolved) return resolved;
  const manual = resolveStoredTheme(safeGet(localStore(), MANUAL_KEY));
  if (manual) return manual;
  return DEFAULT_THEME;
}

export function getThemeMode(): ThemeMode {
  if (safeGet(localStore(), MODE_KEY) !== "manual") return "auto";
  // A manual mode with no usable saved theme is not a preference.
  return resolveStoredTheme(safeGet(localStore(), MANUAL_KEY)) ? "manual" : "auto";
}

export function getThemeState(): ThemeState {
  return { theme: getActiveTheme(), mode: getThemeMode() };
}

function readIndex(): number {
  const raw = safeGet(localStore(), NEXT_INDEX_KEY);
  const parsed = raw === null ? 0 : Number.parseInt(raw, 10);
  if (!Number.isFinite(parsed) || parsed < 0) return 0;
  return parsed % THEME_ORDER.length;
}

function writeSessionTheme(theme: ThemeId): void {
  safeSet(sessionStore(), ACTIVE_KEY, theme);
}

/** Advance to the next theme that is neither current nor recently used. */
function takeNextTheme(): ThemeId {
  const recent = readRecent();
  let index = readIndex();
  let theme = THEME_ORDER[index] ?? DEFAULT_THEME;
  for (let attempt = 0; attempt < THEME_ORDER.length; attempt += 1) {
    if (!recent.includes(theme)) break;
    index = (index + 1) % THEME_ORDER.length;
    theme = THEME_ORDER[index];
  }
  safeSet(localStore(), NEXT_INDEX_KEY, String((index + 1) % THEME_ORDER.length));
  writeSessionTheme(theme);
  rememberRecent(theme);
  applyTheme(theme);
  return theme;
}

async function withRotationLock<T>(task: () => T): Promise<T> {
  const locks = typeof navigator !== "undefined" ? navigator.locks : undefined;
  if (locks?.request) {
    try {
      return await locks.request(LOCK_NAME, { mode: "exclusive" }, async () => task());
    } catch {
      /* fall through to the uncoordinated path */
    }
  }
  return task();
}

/**
 * Resolve and apply the theme for this tab session.
 *
 * Call once, before the first render. Resolves with the active theme so the
 * caller can paint the interface with the correct palette.
 */
export async function initTheme(): Promise<ThemeId> {
  const assigned = resolveStoredTheme(safeGet(sessionStore(), ACTIVE_KEY));
  if (assigned) {
    applyTheme(assigned);
    return assigned;
  }

  const manual = resolveStoredTheme(safeGet(localStore(), MANUAL_KEY));
  if (getThemeMode() === "manual" && manual) {
    writeSessionTheme(manual);
    applyTheme(manual);
    return manual;
  }

  // Paint the likely theme immediately to avoid a flash, then confirm under
  // the lock: concurrent tabs each receive a distinct slot.
  applyTheme(THEME_ORDER[readIndex()] ?? DEFAULT_THEME);

  return withRotationLock(() => {
    const alreadyAssigned = resolveStoredTheme(safeGet(sessionStore(), ACTIVE_KEY));
    if (alreadyAssigned) {
      applyTheme(alreadyAssigned);
      return alreadyAssigned;
    }
    const manualNow = resolveStoredTheme(safeGet(localStore(), MANUAL_KEY));
    if (getThemeMode() === "manual" && manualNow) {
      writeSessionTheme(manualNow);
      applyTheme(manualNow);
      return manualNow;
    }
    return takeNextTheme();
  });
}

/** Manual selection: applies now and is saved as the user's preference. */
export function selectTheme(theme: ThemeId): ThemeState {
  if (!isThemeId(theme)) return { theme: getActiveTheme(), mode: getThemeMode() };
  applyTheme(theme);
  writeSessionTheme(theme);
  safeSet(localStore(), MODE_KEY, "manual");
  safeSet(localStore(), MANUAL_KEY, theme);
  rememberRecent(theme);
  // Automatic rotation resumes after the chosen theme, not on top of it.
  const index = THEME_ORDER.indexOf(theme);
  if (index >= 0) safeSet(localStore(), NEXT_INDEX_KEY, String((index + 1) % THEME_ORDER.length));
  return { theme, mode: "manual" };
}

/** Step through the library by one theme. Used by the header and gallery. */
export function cycleTheme(direction: 1 | -1): ThemeState {
  const current = getActiveTheme();
  const index = Math.max(0, THEME_ORDER.indexOf(current));
  const next = THEME_ORDER[(index + direction + THEME_ORDER.length) % THEME_ORDER.length];
  return selectTheme(next);
}

/** Choose a theme that is not current and not recently used when possible. */
export function randomTheme(): ThemeState {
  const current = getActiveTheme();
  const recent = new Set(readRecent());
  const pool = THEMES.filter((theme) => theme.id !== current && !recent.has(theme.id));
  const source = pool.length > 0 ? pool : THEMES.filter((theme) => theme.id !== current);
  const choice = source[Math.floor(Math.random() * source.length)] ?? THEMES[0];
  return selectTheme(choice.id);
}

/**
 * Resume automatic rotation for fresh sessions. The current session keeps its
 * palette; the next new session continues the fair sequence.
 */
export function resumeAutomaticRotation(): ThemeState {
  const theme = getActiveTheme();
  safeSet(localStore(), MODE_KEY, "auto");
  safeRemove(localStore(), MANUAL_KEY);
  writeSessionTheme(theme);
  applyTheme(theme);
  return { theme, mode: "auto" };
}
