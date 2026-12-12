/** Orbit-view selection shared by the catalogue and the object detail pages.
 *
 * The picks live in localStorage so a reader can add objects from different
 * pages and then open one comparison. The orbit workspace still receives the
 * list in its URL, so a comparison stays shareable.
 */
import { useEffect, useState } from "react";

export interface OrbitPick {
  spkid: string;
  full_name: string;
}

const KEY = "khagolanvesh.orbitSelection";
const EVENT = "khagolanvesh:orbit-selection";
export const MAX_ORBIT_PICKS = 6;

export function readSelection(): OrbitPick[] {
  try {
    const raw = window.localStorage.getItem(KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((item): item is OrbitPick =>
        Boolean(item) && typeof item.spkid === "string" && typeof item.full_name === "string")
      .slice(0, MAX_ORBIT_PICKS);
  } catch {
    return [];
  }
}

function writeSelection(items: OrbitPick[]) {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(items));
  } catch {
    /* storage can be blocked; the in-memory state still works for this page */
  }
  window.dispatchEvent(new Event(EVENT));
}

export function togglePick(pick: OrbitPick) {
  const current = readSelection();
  const next = current.some((item) => item.spkid === pick.spkid)
    ? current.filter((item) => item.spkid !== pick.spkid)
    : current.length >= MAX_ORBIT_PICKS
      ? current
      : [...current, pick];
  writeSelection(next);
}

export function removePick(spkid: string) {
  writeSelection(readSelection().filter((item) => item.spkid !== spkid));
}

export function clearPicks() {
  writeSelection([]);
}

export function useOrbitSelection() {
  const [selected, setSelected] = useState<OrbitPick[]>(() => readSelection());

  useEffect(() => {
    const sync = () => setSelected(readSelection());
    window.addEventListener(EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  return {
    selected,
    max: MAX_ORBIT_PICKS,
    isSelected: (spkid: string) => selected.some((item) => item.spkid === spkid),
    toggle: (pick: OrbitPick) => {
      togglePick(pick);
      setSelected(readSelection());
    },
    remove: (spkid: string) => {
      removePick(spkid);
      setSelected(readSelection());
    },
    clear: () => {
      clearPicks();
      setSelected([]);
    },
  };
}
