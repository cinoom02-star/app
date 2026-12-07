import { STATUS } from "../lib/api";

const TONE = {
  published: "ok", completed: "ok", awaiting_approval: "warn", error: "bad", cancelled: "mute",
  paused: "mute", running: "live", publishing: "live",
};
const CLS = {
  ok: "bg-[hsl(var(--ok)/0.14)] text-[hsl(var(--ok))] border-[hsl(var(--ok)/0.35)]",
  warn: "bg-[hsl(var(--warn)/0.14)] text-[hsl(var(--warn))] border-[hsl(var(--warn)/0.35)]",
  bad: "bg-destructive/15 text-destructive border-destructive/40",
  mute: "bg-muted text-muted-foreground border-border",
  live: "bg-primary/12 text-primary border-primary/40",
};

export const StatusBadge = ({ status, testId }) => {
  const tone = TONE[status] || "live";
  return (
    <span data-testid={testId} className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${CLS[tone]}`}>
      {tone === "live" && <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-current" />}
      {STATUS[status] || status}
    </span>
  );
};

export const PageHeader = ({ title, sub, children }) => (
  <div className="rise mb-8 flex flex-wrap items-end justify-between gap-4">
    <div>
      <h1 className="text-3xl font-extrabold sm:text-4xl">{title}</h1>
      {sub && <p className="mt-2 max-w-2xl text-sm text-muted-foreground">{sub}</p>}
    </div>
    <div className="flex flex-wrap gap-2">{children}</div>
  </div>
);

export const Section = ({ title, children, right, testId, className = "" }) => (
  <section data-testid={testId} className={`card-k rise p-5 ${className}`}>
    {(title || right) && (
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="text-base font-bold md:text-lg">{title}</h2>
        {right}
      </div>
    )}
    {children}
  </section>
);

export const Metric = ({ label, m, prefix = "", testId }) => (
  <div data-testid={testId} className="card-k p-4">
    <div className="text-xs uppercase tracking-wider text-muted-foreground">{label}</div>
    {m?.value === null || m?.value === undefined ? (
      <div className="mt-2 text-sm font-medium text-muted-foreground">Veri mevcut değil</div>
    ) : (
      <div className="mt-1 font-mono text-2xl font-semibold">{prefix}{m.value}</div>
    )}
    <div className="mt-2 line-clamp-2 text-[11px] text-muted-foreground" title={m?.source}>
      {m?.source}{m?.updated_at ? ` · ${new Date(m.updated_at).toLocaleDateString("tr-TR")}` : ""}
    </div>
    {m?.note && <div className="mt-1 text-[11px] text-[hsl(var(--warn))]">{m.note}</div>}
  </div>
);

export const Empty = ({ children, testId }) => (
  <div data-testid={testId} className="rounded-md border border-dashed p-6 text-center text-sm text-muted-foreground">{children}</div>
);

export const Pill = ({ ok, children }) => (
  <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold ${ok ? "bg-[hsl(var(--ok)/0.15)] text-[hsl(var(--ok))]" : "bg-muted text-muted-foreground"}`}>
    {children}
  </span>
);
