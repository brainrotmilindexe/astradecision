import { useEffect, useState } from "react";

/** Read a theme custom property as a concrete CSS colour.
 *
 *  Needed by WebGL (three.js) props, which cannot parse `var(...)`. Everything
 *  else should reference the custom property directly.
 */
export function cssColor(name: string, fallback = "#ffffff"): string {
  if (typeof window === "undefined") return fallback;
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

/** Resolve a theme token and re-resolve whenever the active theme changes. */
export function useThemeColor(name: string, fallback = "#ffffff"): string {
  const [value, setValue] = useState(() => cssColor(name, fallback));
  useEffect(() => {
    const update = () => setValue(cssColor(name, fallback));
    update();
    const observer = new MutationObserver(update);
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    return () => observer.disconnect();
  }, [name, fallback]);
  return value;
}

/** Resolve a `var(--token)` string to a concrete colour. */
export function resolveCssColor(value: string, fallback = "#ffffff"): string {
  const match = /^var\(\s*(--[a-z0-9-]+)\s*\)$/i.exec(value.trim());
  return match ? cssColor(match[1], fallback) : value;
}

/** Re-render a component whenever the active theme changes. */
export function useThemeRevision(): number {
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const observer = new MutationObserver(() => setRevision((current) => current + 1));
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => observer.disconnect();
  }, []);
  return revision;
}
