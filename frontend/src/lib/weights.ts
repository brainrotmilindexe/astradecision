/**
 * Preference-vector helpers used only for interaction.
 *
 * The backend remains authoritative: it validates weights, rejects negatives and
 * recalculates every score. These helpers keep the sliders internally consistent
 * while the user drags them.
 */

export function normalizeWeights(
  weights: Record<string, number>,
  criteria: string[],
): Record<string, number> {
  if (!criteria.length) return {};
  const clipped = criteria.map((key) => Math.max(0, Number(weights[key]) || 0));
  const total = clipped.reduce((sum, value) => sum + value, 0);
  if (total <= 0) {
    const equal = 1 / criteria.length;
    return Object.fromEntries(criteria.map((key) => [key, equal]));
  }
  const out: Record<string, number> = {};
  let assigned = 0;
  criteria.forEach((key, index) => {
    const value = index === criteria.length - 1
      ? 1 - assigned
      : Math.max(0, Number(weights[key]) || 0) / total;
    out[key] = value;
    assigned += value;
  });
  return out;
}

export function redistributeWeights(
  current: Record<string, number>,
  criteria: string[],
  key: string,
  rawValue: number,
): Record<string, number> {
  const value = Math.min(1, Math.max(0, Number.isFinite(rawValue) ? rawValue : 0));
  const others = criteria.filter((criterion) => criterion !== key);
  if (!others.length) return { [key]: 1 };
  const remaining = 1 - value;
  const othersTotal = others.reduce((sum, criterion) => sum + Math.max(0, current[criterion] || 0), 0);
  const next: Record<string, number> = { ...current, [key]: value };
  let assigned = 0;
  others.forEach((criterion, index) => {
    const share = index === others.length - 1
      ? Math.max(0, remaining - assigned)
      : othersTotal > 0
        ? (Math.max(0, current[criterion] || 0) / othersTotal) * remaining
        : remaining / others.length;
    next[criterion] = share;
    assigned += share;
  });
  return normalizeWeights(next, criteria);
}
