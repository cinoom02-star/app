import { useEffect, useState } from "react";
import { api, dt } from "../lib/api";
import { PageHeader } from "../components/kit";

export default function Agents() {
  const [list, setList] = useState([]);
  useEffect(() => {
    const load = () => api.get("/agents").then((r) => setList(r.data));
    load();
    const t = setInterval(load, 6000);
    return () => clearInterval(t);
  }, []);
  return (
    <div>
      <PageHeader title="Ajanlar" sub="12 uzman ajan. Ajanlar birbirleriyle sohbet etmez; CEO görevi aşamalara böler, her aşama tek çağrıyla çalışır (token tasarrufu)." />
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {list.map((a, n) => (
          <div key={a.key} data-testid={`agent-card-${a.key}`} className="card-k rise p-4" style={{ animationDelay: `${n * 30}ms` }}>
            <div className="flex items-start justify-between">
              <div>
                <div className="font-mono text-[11px] text-primary">AJAN {String(n + 1).padStart(2, "0")}</div>
                <div className="font-display text-lg font-bold">{a.name}</div>
              </div>
              <div className="text-right font-mono text-xs"><div className="text-[hsl(var(--ok))]">{a.completed} ✓</div><div className="text-destructive">{a.failed} ✗</div></div>
            </div>
            <p className="mt-1 text-xs text-muted-foreground">{a.specialty}</p>
            <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1 text-xs">
              <dt className="text-muted-foreground">Aktif görev</dt><dd>{a.active_task || "—"}</dd>
              <dt className="text-muted-foreground">Model</dt><dd className="truncate font-mono">{a.last_model || "—"}</dd>
              <dt className="text-muted-foreground">Son işlem</dt><dd className="truncate">{a.last_action || "—"}</dd>
              <dt className="text-muted-foreground">Süre</dt><dd className="font-mono">{a.last_duration_ms != null ? `${a.last_duration_ms} ms` : "—"}</dd>
              <dt className="text-muted-foreground">Token</dt><dd className="font-mono">{a.tokens}</dd>
              <dt className="text-muted-foreground">Zaman</dt><dd>{dt(a.last_at)}</dd>
            </dl>
            {a.last_error && <div className="mt-2 line-clamp-2 text-[11px] text-destructive">{a.last_error}</div>}
          </div>
        ))}
      </div>
    </div>
  );
}
