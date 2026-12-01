import { type CSSProperties, type ReactNode, useEffect } from "react";
import { AlertTriangle, CheckCircle2, Info, Loader2, X } from "lucide-react";
import clsx from "clsx";

export function Panel({
  children,
  className,
  flat,
}: {
  children: ReactNode;
  className?: string;
  flat?: boolean;
}) {
  return <div className={clsx(flat ? "panel-flat" : "panel", className)}>{children}</div>;
}

export function PanelHeader({
  title,
  subtitle,
  actions,
  icon,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="panel-head flex flex-wrap items-start justify-between gap-3 border-b px-5 py-4" style={{ borderColor: "var(--border)" }}>
      <div className="flex items-start gap-3">
        {icon && <div className="mt-0.5" style={{ color: "var(--accent)" }}>{icon}</div>}
        <div>
          <h2 className="font-display text-[15px] font-semibold tracking-tight">{title}</h2>
          {subtitle && (
            <p className="mt-0.5 max-w-3xl text-xs leading-relaxed" style={{ color: "var(--muted)" }}>
              {subtitle}
            </p>
          )}
        </div>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow: string;
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="page-header mb-7 flex flex-wrap items-end justify-between gap-4">
      <div>
        <div className="label mb-2 flex items-center gap-2">
          <span className="inline-block h-1.5 w-1.5 rounded-full" style={{ background: "var(--accent)" }} />
          {eyebrow}
        </div>
        <h1 className="font-display text-[27px] font-semibold leading-tight tracking-tight sm:text-3xl md:text-[34px]">{title}</h1>
        {description && (
          <p className="mt-2 max-w-3xl text-sm leading-relaxed" style={{ color: "var(--muted)" }}>
            {description}
          </p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Stat({
  label,
  value,
  note,
  accent,
  mono = true,
}: {
  label: string;
  value: ReactNode;
  note?: ReactNode;
  accent?: string;
  mono?: boolean;
}) {
  return (
    <div
      className="stat-card panel-flat px-4 py-3.5"
      style={{ "--stat-accent": accent || "var(--accent)" } as CSSProperties}
    >
      <div className="label">{label}</div>
      <div
        className={clsx("stat-value mt-2", mono && "metric")}
        style={{ color: accent || "var(--text)" }}
      >
        {value}
      </div>
      {note && (
        <div className="mt-1.5 text-[11px] leading-snug" style={{ color: "var(--muted)" }}>
          {note}
        </div>
      )}
    </div>
  );
}

export function Badge({
  children,
  tone = "neutral",
  className,
}: {
  children: ReactNode;
  tone?: "neutral" | "good" | "warn" | "bad" | "info" | "violet";
  className?: string;
}) {
  const tones: Record<string, { color: string; bg: string; border: string }> = {
    neutral: { color: "var(--muted)", bg: "var(--surface-2)", border: "var(--border)" },
    good: { color: "var(--success)", bg: "color-mix(in srgb, var(--success) 12%, transparent)", border: "color-mix(in srgb, var(--success) 35%, transparent)" },
    warn: { color: "var(--warning)", bg: "color-mix(in srgb, var(--warning) 14%, transparent)", border: "color-mix(in srgb, var(--warning) 40%, transparent)" },
    bad: { color: "var(--error)", bg: "color-mix(in srgb, var(--error) 14%, transparent)", border: "color-mix(in srgb, var(--error) 40%, transparent)" },
    info: { color: "var(--accent)", bg: "color-mix(in srgb, var(--accent) 13%, transparent)", border: "color-mix(in srgb, var(--accent) 35%, transparent)" },
    violet: { color: "var(--accent-2)", bg: "color-mix(in srgb, var(--accent-2) 14%, transparent)", border: "color-mix(in srgb, var(--accent-2) 38%, transparent)" },
  };
  const palette = tones[tone];
  return (
    <span
      className={clsx("inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10.5px] font-semibold tracking-wide", className)}
      style={{ color: palette.color, background: palette.bg, borderColor: palette.border }}
    >
      {children}
    </span>
  );
}

export function Spinner({ label }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 px-4 py-6 text-sm" style={{ color: "var(--muted)" }}>
      <Loader2 size={16} className="animate-spin" />
      {label || "Computing…"}
    </div>
  );
}

export function ErrorBox({ error }: { error: unknown }) {
  const message = error instanceof Error ? error.message : String(error);
  return (
    <div
      className="flex items-start gap-2 rounded-xl border px-4 py-3 text-sm"
      style={{ borderColor: "color-mix(in srgb, var(--error) 40%, transparent)", background: "color-mix(in srgb, var(--error) 8%, transparent)", color: "var(--error)" }}
    >
      <AlertTriangle size={16} className="mt-0.5 shrink-0" />
      <div>
        <div className="font-semibold">Request failed</div>
        <div className="mt-0.5 text-xs opacity-90">{message}</div>
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon,
  compact,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
  icon?: ReactNode;
  compact?: boolean;
}) {
  return (
    <div
      className={clsx(
        "empty-state flex flex-col items-center justify-center px-6 text-center",
        compact ? "py-8" : "py-14",
      )}
    >
      <div
        className="empty-state-glyph mb-4 flex h-12 w-12 items-center justify-center rounded-2xl"
        style={{ color: "var(--accent)" }}
      >
        {icon || <Info size={20} />}
      </div>
      <div className="font-display text-base font-semibold">{title}</div>
      {description && (
        <p className="mt-2 max-w-md text-sm leading-relaxed" style={{ color: "var(--muted)" }}>
          {description}
        </p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function Note({
  tone = "info",
  children,
}: {
  tone?: "info" | "warn" | "good";
  children: ReactNode;
}) {
  const map = {
    info: { color: "var(--accent)", bg: "color-mix(in srgb, var(--accent) 7%, transparent)", border: "color-mix(in srgb, var(--accent) 25%, transparent)", Icon: Info },
    warn: { color: "var(--warning)", bg: "color-mix(in srgb, var(--warning) 9%, transparent)", border: "color-mix(in srgb, var(--warning) 30%, transparent)", Icon: AlertTriangle },
    good: { color: "var(--success)", bg: "color-mix(in srgb, var(--success) 8%, transparent)", border: "color-mix(in srgb, var(--success) 28%, transparent)", Icon: CheckCircle2 },
  } as const;
  const { color, bg, border, Icon } = map[tone];
  return (
    <div className="flex items-start gap-2 rounded-xl border px-3.5 py-2.5 text-[11.5px] leading-relaxed"
         style={{ color: "var(--muted)", background: bg, borderColor: border }}>
      <Icon size={14} className="mt-0.5 shrink-0" style={{ color }} />
      <div>{children}</div>
    </div>
  );
}

export function Segmented<T extends string>({
  options,
  value,
  onChange,
  size = "md",
}: {
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  size?: "sm" | "md";
}) {
  return (
    <div className="inline-flex flex-wrap rounded-xl border p-0.5" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
      {options.map((option) => {
        const active = option.value === value;
        return (
          <button
            key={option.value}
            onClick={() => onChange(option.value)}
            className={clsx(
              "rounded-[10px] font-medium transition",
              size === "sm" ? "min-h-[32px] px-2.5 py-1 text-[11px] sm:min-h-0" : "min-h-[34px] px-3 py-1.5 text-xs sm:min-h-0",
            )}
            style={{
              background: active ? "var(--surface)" : "transparent",
              color: active ? "var(--text)" : "var(--muted)",
              boxShadow: active ? "0 1px 6px rgba(0,0,0,0.12)" : "none",
            }}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

export function ProgressBar({ value, tone = "var(--accent)" }: { value: number; tone?: string }) {
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full" style={{ background: "var(--surface-3)" }}>
      <div
        className="h-full rounded-full transition-all"
        style={{ width: `${Math.max(0, Math.min(100, value))}%`, background: tone }}
      />
    </div>
  );
}

export function Modal({
  open,
  onClose,
  title,
  children,
  width = 520,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  width?: number;
}) {
  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    if (open) window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-veil-strong backdrop-blur-sm" onClick={onClose} />
      <div className="panel relative z-10 w-full overflow-hidden" style={{ maxWidth: width }}>
        <div className="flex items-center justify-between border-b px-5 py-4" style={{ borderColor: "var(--border)" }}>
          <h3 className="font-display text-base font-semibold">{title}</h3>
          <button className="btn-ghost btn px-2 py-1" onClick={onClose} aria-label="Close">
            <X size={16} />
          </button>
        </div>
        <div className="max-h-[70vh] overflow-y-auto scroll-thin p-5">{children}</div>
      </div>
    </div>
  );
}

export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <label className="block">
      <span className="label mb-1.5 block">{label}</span>
      {children}
      {hint && (
        <span className="mt-1 block text-[11px]" style={{ color: "var(--faint)" }}>
          {hint}
        </span>
      )}
    </label>
  );
}

export function KeyValue({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid gap-x-4 gap-y-2 text-xs sm:grid-cols-2">
      {rows.map(([key, value]) => (
        <div key={key} className="flex items-start justify-between gap-3 border-b py-1" style={{ borderColor: "var(--border)" }}>
          <dt style={{ color: "var(--muted)" }}>{key}</dt>
          <dd className="metric text-right">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
