/** Central theme manager: automatic rotation, manual overrides, application.
 *
 *  Rotation rules
 *  --------------
 *  * A browser tab session keeps the theme it was given (sessionStorage).
 *  * A genuinely new tab session takes the next theme in a fixed sequence and
 *    advances the shared counter (localStorage).
 *  * Manual selection only affects the current session and never advances the
 *    counter, so resuming automatic rotation continues where it left off.
 *  * Theme assignment happens under the Web Locks API when available so two
 *    tabs opening at once cannot take the same slot.
 *
 *  Every storage access is guarded: private mode, a full quota or disabled
 *  storage falls back to Solar Observatory instead of breaking the UI.
 */
import {
  DEFAULT_THEME,
  THEME_ORDER,
  isThemeId,
  type ThemeId,
} from "./themes";

const ACTIVE_KEY = "astradecision:theme:active"; // sessionStorage
const NEXT_INDEX_KEY = "astradecision:theme:next"; // localStorage
const MODE_KEY = "astradecision:theme:mode"; // localStorage: auto | manual
const MANUAL_KEY = "astradecision:theme:manual"; // localStorage
const LOCK_NAME = "astradecision-theme-rotation";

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

/** Apply a theme to the document. The only place that touches the DOM theme. */
export function applyTheme(theme: ThemeId): void {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  root.dataset.theme = theme;
  // The palettes are dark surfaces; the class keeps native controls dark too.
  root.classList.add("dark");
  root.style.colorScheme = "dark";
}

export function getActiveTheme(): ThemeId {
  const stored = safeGet(sessionStore(), ACTIVE_KEY);
  if (isThemeId(stored)) return stored;
  const manual = safeGet(localStore(), MANUAL_KEY);
  if (isThemeId(manual)) return manual;
  return DEFAULT_THEME;
}

export function getThemeMode(): ThemeMode {
  return safeGet(localStore(), MODE_KEY) === "manual" ? "manual" : "auto";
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

/** Take the next theme and advance the shared rotation counter. */
function takeNextTheme(): ThemeId {
  const index = readIndex();
  const theme = THEME_ORDER[index] ?? DEFAULT_THEME;
  safeSet(localStore(), NEXT_INDEX_KEY, String((index + 1) % THEME_ORDER.length));
  writeSessionTheme(theme);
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
  const assigned = safeGet(sessionStore(), ACTIVE_KEY);
  if (isThemeId(assigned)) {
    applyTheme(assigned);
    return assigned;
  }

  const manual = safeGet(localStore(), MANUAL_KEY);
  if (getThemeMode() === "manual" && isThemeId(manual)) {
    writeSessionTheme(manual);
    applyTheme(manual);
    return manual;
  }

  // Paint the likely theme immediately to avoid a flash, then confirm under
  // the lock: concurrent tabs each receive a distinct slot.
  applyTheme(THEME_ORDER[readIndex()] ?? DEFAULT_THEME);

  return withRotationLock(() => {
    const alreadyAssigned = safeGet(sessionStore(), ACTIVE_KEY);
    if (isThemeId(alreadyAssigned)) {
      applyTheme(alreadyAssigned);
      return alreadyAssigned;
    }
    const manualNow = safeGet(localStore(), MANUAL_KEY);
    if (getThemeMode() === "manual" && isThemeId(manualNow)) {
      writeSessionTheme(manualNow);
      applyTheme(manualNow);
      return manualNow;
    }
    return takeNextTheme();
  });
}

/** Manual selection: applies now, for this session, without touching rotation. */
export function selectTheme(theme: ThemeId): ThemeState {
  applyTheme(theme);
  writeSessionTheme(theme);
  safeSet(localStore(), MODE_KEY, "manual");
  safeSet(localStore(), MANUAL_KEY, theme);
  return { theme, mode: "manual" };
}

/**
 * Resume automatic rotation. The current session keeps its palette; the next
 * new session continues the fixed sequence from the stored counter.
 */
export function resumeAutomaticRotation(): ThemeState {
  const theme = getActiveTheme();
  safeSet(localStore(), MODE_KEY, "auto");
  safeRemove(localStore(), MANUAL_KEY);
  writeSessionTheme(theme);
  applyTheme(theme);
  return { theme, mode: "auto" };
}
