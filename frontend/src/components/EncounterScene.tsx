import { Suspense, useMemo, useState } from "react";
import { Canvas } from "@react-three/fiber";
import { Billboard, Html, Line, OrbitControls, Stars, useTexture } from "@react-three/drei";
import * as THREE from "three";
import type { NeoApproach } from "../lib/api";
import { resolveCssColor, useThemeColor, useThemeRevision } from "../lib/themeColors";
import {
  EARTH_SCENE_RADIUS,
  categoryColor,
  categoryOf,
  distanceRings,
  encounterPosition,
  hasResolvedPosition,
  latLonToVector,
  markerRadius,
} from "../lib/tracker";

interface SceneProps {
  items: NeoApproach[];
  selectedId: string | null;
  onSelect: (item: NeoApproach) => void;
  logScale: boolean;
  height?: number;
  resetKey?: number;
}

function Graticule() {
  const radius = EARTH_SCENE_RADIUS * 1.002;
  const gridColor = useThemeColor("--info", "#7dd3fc");
  const latitudeLines = useMemo(
    () => [-60, -30, 0, 30, 60].map((lat) => {
      const y = radius * Math.sin((lat * Math.PI) / 180);
      const ring = radius * Math.cos((lat * Math.PI) / 180);
      return Array.from({ length: 97 }, (_, index) => {
        const angle = (index / 96) * Math.PI * 2;
        return [Math.cos(angle) * ring, y, Math.sin(angle) * ring] as [number, number, number];
      });
    }),
    [radius],
  );
  const meridianLines = useMemo(
    () => [0, 30, 60, 90, 120, 150].map((lon) =>
      Array.from({ length: 97 }, (_, index) => {
        const lat = -90 + (index / 96) * 180;
        return latLonToVector(lat, lon, radius);
      }),
    ),
    [radius],
  );
  return (
    <group>
      {latitudeLines.map((points, index) => (
        <Line key={`lat-${index}`} points={points} color={gridColor} transparent opacity={0.14} lineWidth={0.4} />
      ))}
      {meridianLines.map((points, index) => (
        <Line key={`lon-${index}`} points={points} color={gridColor} transparent opacity={0.1} lineWidth={0.4} />
      ))}
    </group>
  );
}

function Earth() {
  // Deliberately static: resolved markers use Earth-fixed sub-points, so the
  // reference sphere must not rotate underneath them.
  const texture = useTexture("/textures/earth-blue-marble.jpg");
  texture.colorSpace = THREE.SRGBColorSpace;
  const atmosphere = useThemeColor("--accent", "#22d3ee");
  return (
    <group>
      <mesh>
        <sphereGeometry args={[EARTH_SCENE_RADIUS, 64, 64]} />
        <meshBasicMaterial map={texture} toneMapped={false} />
      </mesh>
      <Graticule />
      <mesh scale={1.16}>
        <sphereGeometry args={[EARTH_SCENE_RADIUS, 32, 32]} />
        <meshBasicMaterial
          color={atmosphere}
          transparent
          opacity={0.05}
          side={THREE.BackSide}
        />
      </mesh>
      <Html position={[0, -EARTH_SCENE_RADIUS - 0.13, 0]} center style={{ pointerEvents: "none" }}>
        <span className="whitespace-nowrap text-[9px] font-semibold uppercase tracking-[0.2em] text-[var(--accent)]">
          Earth
        </span>
      </Html>
    </group>
  );
}

function Ring({ radius, label, angle = 0 }: { radius: number; label: string; angle?: number }) {
  const points = useMemo(() => {
    const segments = 160;
    return Array.from({ length: segments + 1 }, (_, index) => {
      const angle = (index / segments) * Math.PI * 2;
      return [Math.cos(angle) * radius, 0, Math.sin(angle) * radius] as [number, number, number];
    });
  }, [radius]);
  const ringColor = useThemeColor("--accent", "#22d3ee");
  return (
    <>
      <Line points={points} color={ringColor} transparent opacity={0.16} lineWidth={0.7} />
      <Html
        position={[Math.cos(angle) * radius, 0, Math.sin(angle) * radius]}
        center
        style={{ pointerEvents: "none" }}
      >
        <span className="whitespace-nowrap rounded bg-veil px-1 py-0.5 text-[9.5px] tracking-wide text-[var(--faint)]">
          {label}
        </span>
      </Html>
    </>
  );
}

function EncounterMarker({
  item,
  index,
  maxAu,
  maxDiameter,
  logScale,
  selected,
  onSelect,
}: {
  item: NeoApproach;
  index: number;
  maxAu: number;
  maxDiameter: number;
  logScale: boolean;
  selected: boolean;
  onSelect: (item: NeoApproach) => void;
}) {
  const [hovered, setHovered] = useState(false);
  const position = useMemo(
    () => encounterPosition(item, maxAu, logScale, index),
    [item, maxAu, logScale, index],
  );
  const radius = useMemo(
    () => markerRadius(item.diameter_mean_km, maxDiameter),
    [item.diameter_mean_km, maxDiameter],
  );
  const category = categoryOf(item);
  // Theme tokens are resolved here because WebGL cannot parse var(...); the
  // revision hook re-renders the marker when the palette changes.
  useThemeRevision();
  const color = resolveCssColor(categoryColor(category, selected), "#8ea8a2");
  const resolved = hasResolvedPosition(item);
  const surfacePoint = useMemo(() => {
    const vector = new THREE.Vector3(...position);
    const length = vector.length() || 1;
    return vector.multiplyScalar(EARTH_SCENE_RADIUS / length).toArray() as [number, number, number];
  }, [position]);

  return (
    <group>
      <Line
        points={resolved ? [surfacePoint, position] : [[0, 0, 0], position]}
        color={color}
        transparent
        opacity={selected ? 0.55 : resolved ? 0.18 : 0.08}
        lineWidth={selected ? 1.4 : 0.5}
      />
      {resolved && (
        <mesh position={surfacePoint}>
          <sphereGeometry args={[0.011, 12, 12]} />
          <meshBasicMaterial color={color} transparent opacity={0.9} />
        </mesh>
      )}
      <mesh
        position={position}
        onClick={(event) => {
          event.stopPropagation();
          onSelect(item);
        }}
        onPointerOver={(event) => {
          event.stopPropagation();
          setHovered(true);
          document.body.style.cursor = "pointer";
        }}
        onPointerOut={() => {
          setHovered(false);
          document.body.style.cursor = "default";
        }}
      >
        <sphereGeometry args={[selected ? radius * 1.35 : radius, 16, 16]} />
        <meshStandardMaterial
          color={color}
          emissive={color}
          emissiveIntensity={selected ? 1.1 : 0.55}
          roughness={0.35}
          metalness={0.1}
        />
      </mesh>
      {selected && (
        <Billboard position={position}>
          <mesh>
            <ringGeometry args={[radius * 2.6, radius * 3.05, 40]} />
            <meshBasicMaterial color={resolveCssColor(categoryColor(category, true), "#d7c6a3")} transparent opacity={0.8} side={THREE.DoubleSide} />
          </mesh>
        </Billboard>
      )}
      {(hovered || selected) && (
        <Html position={position} center={false} style={{ pointerEvents: "none", transform: "translate(12px, -16px)" }}>
          <div className="w-[210px] rounded-lg border border-veil bg-veil-strong px-2.5 py-2 text-[10px] text-[var(--text)] shadow-xl">
            <div className="flex items-center justify-between gap-2">
              <span className="truncate font-semibold text-[var(--text)]">{item.des}</span>
              {item.is_pha && <span className="text-[9px] font-bold uppercase tracking-wider text-[var(--error)]">PHA</span>}
            </div>
            <div className="mt-1 grid grid-cols-2 gap-x-2 gap-y-0.5 font-mono text-[9px] text-[var(--muted)]">
              <span>Miss</span>
              <span className="text-right text-[var(--accent)]">{item.miss_distance_au.toFixed(4)} AU</span>
              <span>Velocity</span>
              <span className="text-right text-[var(--accent)]">{item.velocity_km_s.toFixed(2)} km/s</span>
              <span>Diameter</span>
              <span className="text-right text-[var(--accent)]">
                {item.diameter_mean_km ? `${(item.diameter_mean_km * 1000).toFixed(0)} m` : "not published"}
              </span>
              <span>Sub-point</span>
              <span className={`text-right ${resolved ? "text-[var(--success)]" : "text-[var(--warning)]"}`}>
                {resolved
                  ? `${item.position.lat_text} ${item.position.lon_text}`
                  : item.position?.status === "pending"
                    ? "resolving…"
                    : "illustrative"}
              </span>
            </div>
            <div className="mt-1 text-[8.5px] text-[var(--faint)]">Click for object detail</div>
          </div>
        </Html>
      )}
    </group>
  );
}

function SceneContent({
  items,
  selectedId,
  onSelect,
  logScale,
}: Omit<SceneProps, "height" | "resetKey">) {
  const maxAu = useMemo(
    () => Math.max(...items.map((item) => item.miss_distance_au), 0.01),
    [items],
  );
  const maxDiameter = useMemo(
    () => Math.max(...items.map((item) => item.diameter_mean_km || 0), 0.001),
    [items],
  );
  const rings = useMemo(() => distanceRings(maxAu, logScale), [maxAu, logScale]);
  const keyLight = useThemeColor("--text", "#e6f3ff");
  const fillLight = useThemeColor("--info", "#a8dfff");
  const rimLight = useThemeColor("--accent-2", "#b46cff");

  return (
    <Suspense fallback={null}>
      <ambientLight intensity={0.95} />
      <directionalLight position={[4, 5, 3]} intensity={2.1} color={keyLight} />
      <pointLight position={[0, 0, 3]} intensity={0.9} color={fillLight} />
      <pointLight position={[-3, -2, -4]} intensity={0.6} color={rimLight} />
      <Stars radius={60} depth={30} count={2600} factor={3.2} saturation={0} fade speed={0.3} />
      <Earth />
      {rings.map((ring, index) => (
        <Ring key={ring.label} radius={ring.radius} label={ring.label} angle={index * 1.35 + 0.4} />
      ))}
      {items.map((item, index) => (
        <EncounterMarker
          key={item.id}
          item={item}
          index={index}
          maxAu={maxAu}
          maxDiameter={maxDiameter}
          logScale={logScale}
          selected={selectedId === item.id}
          onSelect={onSelect}
        />
      ))}
      <OrbitControls
        enablePan={false}
        minDistance={1.35}
        maxDistance={9}
        rotateSpeed={0.6}
        zoomSpeed={0.8}
        enableDamping
        dampingFactor={0.08}
      />
    </Suspense>
  );
}

export function EncounterScene({
  items,
  selectedId,
  onSelect,
  logScale,
  height = 520,
  resetKey = 0,
}: SceneProps) {
  const resolvedCount = items.filter((item) => hasResolvedPosition(item)).length;
  const pendingCount = items.filter((item) => item.position?.status === "pending").length;

  return (
    <div className="relative w-full overflow-hidden rounded-b-[18px]" style={{ height }}>
      <div
        className="absolute inset-0"
        style={{ background: "radial-gradient(circle at 50% 45%, var(--bg-3) 0%, var(--bg-2) 55%, var(--bg) 100%)" }}
      />
      <Canvas
        key={resetKey}
        camera={{ position: [0, 1.75, 4.5], fov: 46, near: 0.05, far: 200 }}
        dpr={[1, 2]}
        gl={{ antialias: true, alpha: true }}
      >
        <SceneContent items={items} selectedId={selectedId} onSelect={onSelect} logScale={logScale} />
      </Canvas>

      <div className="pointer-events-none absolute left-3 top-3 flex flex-wrap gap-1.5 text-[10px]">
        <span className="inline-flex items-center gap-1 rounded-full border border-veil bg-veil px-2 py-0.5 text-[var(--accent)]">
          <span className="h-1.5 w-1.5 rounded-full bg-[var(--accent)]" /> other NEO
        </span>
        <span className="inline-flex items-center gap-1 rounded-full border border-veil bg-veil px-2 py-0.5 text-[var(--error)]">
          <span className="h-1.5 w-1.5 rounded-full bg-[var(--error)]" /> PHA
        </span>
        <span className="inline-flex items-center gap-1 rounded-full border border-veil bg-veil px-2 py-0.5 text-[var(--warning)]">
          <span className="h-1.5 w-1.5 rounded-full bg-[var(--warning)]" /> &lt; 1 lunar distance
        </span>
        <span className="inline-flex items-center gap-1 rounded-full border border-veil bg-veil px-2 py-0.5 text-[var(--accent-3)]">
          <span className="h-1.5 w-1.5 rounded-full bg-[var(--accent-3)]" /> selected
        </span>
        <span className="inline-flex items-center gap-1 rounded-full border border-veil bg-veil px-2 py-0.5 text-[var(--success)]">
          <span className="h-1.5 w-1.5 rounded-full border border-[var(--success)] bg-[var(--success)]" /> Horizons sub-point
        </span>
        <span className="inline-flex items-center gap-1 rounded-full border border-veil bg-veil px-2 py-0.5 text-[var(--muted)]">
          ✳ illustrative fallback
        </span>
      </div>

      <div className="pointer-events-none absolute bottom-3 left-3 right-3 flex flex-wrap items-end justify-between gap-2 text-[10px] text-[var(--muted)]">
        <span className="max-w-[74%] rounded-lg border border-veil bg-veil-strong px-2.5 py-1.5 leading-snug text-[var(--muted)] backdrop-blur-sm">
          <strong className="text-[var(--text)]">Distance:</strong> measured miss distance, mapped to a{" "}
          {logScale ? "logarithmic" : "linear"} radius and <em>not proportional</em> to the scene.{" "}
          <strong className="text-[var(--text)]">Sub-points:</strong>{" "}
          {items.length === 0
            ? "no encounters in view"
            : resolvedCount === items.length
              ? `all ${items.length} resolved by JPL Horizons (derived from geocentric RA/Dec and GMST).`
              : `${resolvedCount} of ${items.length} resolved by JPL Horizons (derived from geocentric RA/Dec and GMST); ${pendingCount > 0 ? `${pendingCount} resolving, ` : ""}the rest use illustrative directions.`}{" "}
          Marker size and rings are illustrative.
        </span>
        <span className="rounded border border-veil bg-veil px-2 py-0.5">
          drag to rotate · scroll to zoom
        </span>
      </div>

      {!items.length && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <div className="rounded-xl border border-veil bg-veil-strong px-4 py-3 text-center text-[11px] text-[var(--muted)]">
            No encounters match the active filters.
          </div>
        </div>
      )}
    </div>
  );
}

