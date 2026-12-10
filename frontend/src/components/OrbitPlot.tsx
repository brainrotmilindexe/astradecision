import { useMemo } from "react";

/**
 * OrbitPlot — a static, element-based drawing of one osculating orbit.
 *
 * It is NOT a trajectory simulation and NOT a propagation. The curve is the
 * Keplerian ellipse implied by the reported semi-major axis, eccentricity and
 * inclination at the reported epoch, drawn in the orbital plane and tilted by
 * the inclination for display. Earth's orbit is drawn as a 1 AU circle for
 * scale. Crossing curves do not mean the objects meet: the third dimension and
 * their positions along the orbit are not shown.
 */
export interface OrbitPlotProps {
  aAu: number | null;
  e: number | null;
  iDeg: number | null;
  label: string;
  height?: number;
}

const SEGMENTS = 240;

export function OrbitPlot({ aAu, e, iDeg, label, height = 300 }: OrbitPlotProps) {
  const geometry = useMemo(() => {
    if (!aAu || aAu <= 0 || e === null || e < 0 || e >= 1) return null;
    const iRad = ((iDeg ?? 0) * Math.PI) / 180;
    // Extent covers both the asteroid's aphelion and Earth's orbit.
    const extent = Math.max(aAu * (1 + e), 1.15);
    const points: { x: number; y: number }[] = [];
    for (let step = 0; step <= SEGMENTS; step += 1) {
      const nu = (step / SEGMENTS) * 2 * Math.PI;
      const r = (aAu * (1 - e * e)) / (1 + e * Math.cos(nu));
      // Position in the orbital plane, perihelion along +x.
      const px = r * Math.cos(nu);
      const py = r * Math.sin(nu);
      // Tilt the orbital plane by the inclination about the line of nodes.
      points.push({ x: px, y: py * Math.cos(iRad) });
    }
    return { points, extent, iRad };
  }, [aAu, e, iDeg]);

  if (!geometry) {
    return (
      <div className="flex h-[220px] items-center justify-center rounded-xl border text-xs"
           style={{ borderColor: "var(--border)", color: "var(--muted)" }}>
        Orbital elements are incomplete, so no orbit can be drawn.
      </div>
    );
  }

  const size = 520;
  const center = size / 2;
  // Keep room for the apsis labels, which sit outside the orbit.
  const scale = (size / 2 - 44) / geometry.extent;
  const toScreen = (x: number, y: number) => ({
    cx: center + x * scale,
    cy: center - y * scale,
  });
  const path = geometry.points
    .map((point, index) => {
      const { cx, cy } = toScreen(point.x, point.y);
      return `${index === 0 ? "M" : "L"}${cx.toFixed(2)},${cy.toFixed(2)}`;
    })
    .join(" ");
  const perihelion = toScreen(aAu! * (1 - e!), 0);
  const aphelion = toScreen(-aAu! * (1 + e!), 0);

  return (
    <figure className="m-0">
      <svg
        viewBox={`0 0 ${size} ${size}`}
        style={{ width: "100%", height, display: "block" }}
        role="img"
        aria-label={`Orbit of ${label}: semi-major axis ${aAu?.toFixed(3)} AU, eccentricity ${e?.toFixed(3)}, inclination ${(iDeg ?? 0).toFixed(1)} degrees`}
      >
        <defs>
          <radialGradient id="sun-glow">
            <stop offset="0%" stopColor="var(--warning)" stopOpacity="0.9" />
            <stop offset="100%" stopColor="var(--warning)" stopOpacity="0" />
          </radialGradient>
        </defs>
        <circle cx={center} cy={center} r={size / 2 - 4} fill="none"
                stroke="var(--border)" strokeDasharray="2 6" strokeWidth="0.6" />
        {/* Earth's orbit: 1 AU circle, heliocentric */}
        <circle cx={center} cy={center} r={1 * scale} fill="none"
                stroke="var(--accent-3)" strokeWidth="1" strokeDasharray="4 4" opacity="0.75" />
        <text x={center + 1 * scale + 4} y={center - 4} fontSize="9" fill="var(--accent-3)">
          Earth (1 AU)
        </text>
        {/* Asteroid orbit */}
        <path d={path} fill="none" stroke="var(--accent)" strokeWidth="1.8" />
        {/* Sun */}
        <circle cx={center} cy={center} r="18" fill="url(#sun-glow)" />
        <circle cx={center} cy={center} r="4.5" fill="var(--warning)" />
        <text x={center + 8} y={center + 16} fontSize="9" fill="var(--warning)">Sun</text>
        {/* Apsides */}
        <circle cx={perihelion.cx} cy={perihelion.cy} r="3" fill="var(--accent)" />
        <text x={perihelion.cx + 6} y={perihelion.cy + 12} fontSize="9" fill="var(--muted)">
          perihelion {(aAu! * (1 - e!)).toFixed(2)} AU
        </text>
        <circle cx={aphelion.cx} cy={aphelion.cy} r="3" fill="var(--accent)" />
        <text x={4} y={aphelion.cy + 16} fontSize="9" fill="var(--muted)" textAnchor="start">
          aphelion {(aAu! * (1 + e!)).toFixed(2)} AU
        </text>
      </svg>
      <figcaption className="mt-1 text-[10px] leading-snug" style={{ color: "var(--muted)" }}>
        Static drawing of the osculating elements at the reported epoch: a = {aAu?.toFixed(3)} AU,
        e = {e?.toFixed(3)}, i = {(iDeg ?? 0).toFixed(1)}°. The plane is tilted by the inclination for
        display only. This is not a propagated trajectory, and crossing the Earth circle does not
        mean the object approaches Earth.
      </figcaption>
    </figure>
  );
}
