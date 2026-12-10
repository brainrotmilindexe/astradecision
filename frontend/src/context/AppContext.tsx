import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type DataStatus } from "../lib/api";
import { normalizeWeights, redistributeWeights } from "../lib/weights";
import type { ThemeId } from "../theme/themes";
import {
  cycleTheme,
  getThemeState,
  randomTheme,
  resumeAutomaticRotation,
  selectTheme,
  type ThemeMode,
} from "../theme/themeManager";

export type CriterionKey = "delta_v" | "duration" | "diameter" | "occ";
export type Normalization = "minmax" | "percentile";

interface Config {
  criteria: CriterionKey[];
  weights: Record<string, number>;
  normalization: Normalization;
  presetKey: string;
  presetName: string;
}

interface AppState {
  theme: ThemeId;
  themeMode: ThemeMode;
  setTheme: (id: ThemeId) => void;
  cycleTheme: (direction: 1 | -1) => void;
  randomTheme: () => void;
  resumeAutoRotation: () => void;
  config: Config;
  setPreset: (preset: DataStatus["presets"][number]) => void;
  setWeight: (key: CriterionKey, rawValue: number) => void;
  setWeightsDirect: (weights: Record<string, number>, name?: string) => void;
  toggleCriterion: (key: CriterionKey) => void;
  setNormalization: (method: Normalization) => void;
  resetWeights: () => void;
  status?: DataStatus;
  statusLoading: boolean;
  compareIds: number[];
  toggleCompare: (id: number) => void;
  clearCompare: () => void;
  toast: string | null;
  notify: (message: string) => void;
}

const BALANCED: Record<string, number> = {
  delta_v: 1 / 3,
  duration: 1 / 3,
  diameter: 1 / 3,
};

const AppContext = createContext<AppState | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  // Theme resolution and persistence belong to the theme manager; the session
  // theme is already applied before this provider mounts.
  const [themeState, setThemeState] = useState(() => getThemeState());
  const [config, setConfig] = useState<Config>({
    criteria: ["delta_v", "duration", "diameter"],
    weights: { ...BALANCED },
    normalization: "minmax",
    presetKey: "balanced",
    presetName: "Balanced",
  });
  const [compareIds, setCompareIds] = useState<number[]>(() => {
    try {
      return JSON.parse(localStorage.getItem("astradecision-compare") || "[]");
    } catch {
      return [];
    }
  });
  const [toast, setToast] = useState<string | null>(null);

  const { data: status, isLoading: statusLoading } = useQuery({
    queryKey: ["status"],
    queryFn: api.status,
    refetchInterval: 60_000,
  });

  useEffect(() => {
    localStorage.setItem("astradecision-compare", JSON.stringify(compareIds));
  }, [compareIds]);

  const notify = useCallback((message: string) => {
    setToast(message);
    window.setTimeout(() => setToast((current) => (current === message ? null : current)), 3200);
  }, []);

  const setPreset = useCallback((preset: DataStatus["presets"][number]) => {
    setConfig({
      criteria: preset.criteria as CriterionKey[],
      weights: normalizeWeights(preset.weights, preset.criteria),
      normalization: "minmax",
      presetKey: preset.key,
      presetName: preset.name,
    });
  }, []);

  const setWeight = useCallback((key: CriterionKey, rawValue: number) => {
    setConfig((current) => ({
      ...current,
      weights: redistributeWeights(current.weights, current.criteria, key, rawValue),
      presetKey: "custom",
      presetName: "Custom profile",
    }));
  }, []);

  const setWeightsDirect = useCallback((weights: Record<string, number>, name?: string) => {
    setConfig((current) => ({
      ...current,
      weights: normalizeWeights(weights, current.criteria),
      presetKey: "custom",
      presetName: name || "Custom profile",
    }));
  }, []);

  const toggleCriterion = useCallback((key: CriterionKey) => {
    setConfig((current) => {
      const active = current.criteria.includes(key);
      if (active && current.criteria.length === 1) return current;
      const criteria = active
        ? current.criteria.filter((c) => c !== key)
        : [...current.criteria, key];
      const retained = Object.fromEntries(
        criteria.map((c) => [c, current.weights[c] ?? 0]),
      );
      return {
        ...current,
        criteria,
        weights: normalizeWeights(retained, criteria),
        presetKey: "custom",
        presetName: "Custom profile",
      };
    });
  }, []);

  const setNormalization = useCallback((method: Normalization) => {
    setConfig((current) => ({ ...current, normalization: method }));
  }, []);

  const resetWeights = useCallback(() => {
    setConfig((current) => ({
      ...current,
      weights: Object.fromEntries(current.criteria.map((c) => [c, 1 / current.criteria.length])),
      presetKey: "custom",
      presetName: "Equal weights",
    }));
  }, []);

  const toggleCompare = useCallback((id: number) => {
    setCompareIds((current) => {
      if (current.includes(id)) return current.filter((x) => x !== id);
      if (current.length >= 6) return current;
      return [...current, id];
    });
  }, []);

  const value = useMemo<AppState>(
    () => ({
      theme: themeState.theme,
      themeMode: themeState.mode,
      setTheme: (id: ThemeId) => setThemeState(selectTheme(id)),
      cycleTheme: (direction: 1 | -1) => setThemeState(cycleTheme(direction)),
      randomTheme: () => setThemeState(randomTheme()),
      resumeAutoRotation: () => setThemeState(resumeAutomaticRotation()),
      config,
      setPreset,
      setWeight,
      setWeightsDirect,
      toggleCriterion,
      setNormalization,
      resetWeights,
      status,
      statusLoading,
      compareIds,
      toggleCompare,
      clearCompare: () => setCompareIds([]),
      toast,
      notify,
    }),
    [
      themeState, config, setPreset, setWeight, setWeightsDirect, toggleCriterion,
      setNormalization, resetWeights, status, statusLoading, compareIds,
      toggleCompare, toast, notify,
    ],
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp(): AppState {
  const context = useContext(AppContext);
  if (!context) throw new Error("useApp must be used within AppProvider");
  return context;
}

export function useAnalysisConfig() {
  const { config } = useApp();
  return useMemo(
    () => ({
      criteria: config.criteria,
      weights: config.weights,
      normalization: config.normalization,
      renormalize_weights: true,
    }),
    [config],
  );
}
