import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg, STATUS } from "../lib/api";
import { PageHeader, Section, Metric, Empty } from "../components/kit";
import { Button } from "../components/ui/button";
import { Progress } from "../components/ui/progress";
import { AlertTriangle, CheckCircle2, RefreshCw } from "lucide-react";

const METRICS = [
  ["active_listings", "Aktif ilan"], ["draft_listings", "Taslak ilan"], ["visits", "Ziyaret"], ["views", "Gösterim"],
  ["clicks", "Tıklama"], ["favorites", "Favori"], ["orders", "Sipariş"], ["conversion_rate", "Dönüşüm %"],
  ["revenue", "Satış geliri", "$"], ["production_cost", "Üretim gideri", "$"], ["shipping_cost", "Kargo gideri", "$"],
  ["etsy_fees", "Etsy kesintileri", "$"], ["ad_spend", "Reklam gideri", "$"], ["net_profit", "Gerçekleşen net kâr", "$"],
  ["pinterest_clicks", "Pinterest dış tıklama"],
];

const Report = ({ r, onGen }) => (
  <Section title={`Sabah raporu · ${r.date}`} testId="daily-report" right={<Button size="sm" variant="outline" onClick={onGen} data-testid="report-generate-btn"><RefreshCw size={14} className="mr-1" />Yenile</Button>}>
    <div className="grid gap-6 md:grid-cols-2">
      <div>
        <div className="text-xs uppercase tracking-wider text-muted-foreground">Günün görevleri</div>
        <ol className="mt-2 space-y-2 text-sm">
          {r.top_tasks.length ? r.top_tasks.map((t, i) => (
            <li key={i} className="flex gap-2"><span className="font-mono text-primary">{i + 1}.</span>{t}</li>
          )) : <li className="text-muted-foreground">Açık görev yok.</li>}
        </ol>
      </div>
      <div className="space-y-3 text-sm">
        <div className="text-xs uppercase tracking-wider text-muted-foreground">Nakit & ödeme uyarıları</div>
        {r.cash_warnings.map((w, i) => <div key={i} className="flex gap-2"><AlertTriangle size={14} className="mt-0.5 shrink-0 text-[hsl(var(--warn))]" />{w}</div>)}
        <div className="font-mono text-xs text-muted-foreground">Ücretli AI harcaması: ${r.costs.paid_ai_spent_usd} · Bekleyen ilan ücreti (tahmini): ${r.costs.pending_listing_fees_usd} · Son 24s AI çağrısı: {r.costs.ai_calls_24h}</div>
        {r.errors.length > 0 && <div className="text-destructive">Son 24 saatte {r.errors.length} hata — Sistem Logları'na bakın.</div>}
      </div>
    </div>
  </Section>
);

export default function Dashboard() {
  const [d, setD] = useState(null);
  const [r, setR] = useState(null);
  const load = () => {
    api.get("/dashboard").then((x) => setD(x.data)).catch((e) => toast.error(errMsg(e)));
    api.get("/report/daily").then((x) => setR(x.data)).catch(() => {});
  };
  useEffect(load, []);
  const gen = () => api.post("/report/generate").then((x) => { setR(x.data); toast.success("Rapor güncellendi"); });
  if (!d) return <div className="text-muted-foreground">Yükleniyor…</div>;
  return (
    <div className="space-y-8">
      <PageHeader title="Ana Panel" sub="Yalnızca gerçek veri. Kaynağı olmayan metrik 'Veri mevcut değil' olarak gösterilir.">
        <div data-testid="days-left" className="rounded-md border bg-card px-4 py-2 text-right">
          <div className="font-mono text-3xl font-semibold text-primary">{d.days_left}</div>
          <div className="text-[11px] text-muted-foreground">gün kaldı · 14 Şubat 2027</div>
        </div>
      </PageHeader>
      {r && <Report r={r} onGen={gen} />}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
        {METRICS.map(([k, l, p]) => <Metric key={k} label={l} m={d.metrics[k]} prefix={p} testId={`metric-${k}`} />)}
      </div>
      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Section title="KzlyStore iş planı" testId="business-plan">
          {!d.plan.verified && <div className="mb-3 text-xs text-[hsl(var(--warn))]">Mağaza sayıları doğrulanmadı — Printify ürün senkronu yapın.</div>}
          <div className="space-y-4">
            {d.plan.phases.map((p) => (
              <div key={p.id} data-testid={`plan-phase-${p.order}`}>
                <div className="flex justify-between text-sm"><span className="font-semibold">{p.title}</span><span className="font-mono text-xs text-muted-foreground">{p.window}</span></div>
                {p.target > 0 && (
                  <>
                    <Progress value={p.verified_count != null ? Math.min(100, (p.verified_count / p.target) * 100) : 0} className="mt-2 h-1.5" />
                    <div className="mt-1 text-xs text-muted-foreground">
                      {p.verified_count != null ? `Doğrulanan: ${p.verified_count}/${p.target} · eksik ${p.remaining}` : `Bildirilen: ${p.reported ?? "—"}/${p.target} (doğrulanmadı)`}
                    </div>
                  </>
                )}
                {p.notes && <div className="text-xs text-muted-foreground">{p.notes}</div>}
              </div>
            ))}
          </div>
        </Section>
        <Section title="Üretim hattı" testId="pipeline-summary" right={<Link to="/komut" className="text-xs text-primary">Yeni komut →</Link>}>
          {Object.keys(d.pipeline).length === 0 ? <Empty>Henüz görev yok.</Empty> : (
            <div className="space-y-2">
              {Object.entries(d.pipeline).map(([s, c]) => (
                <div key={s} className="flex items-center justify-between text-sm"><span>{STATUS[s] || s}</span><span className="font-mono">{c}</span></div>
              ))}
            </div>
          )}
          <div className="mt-4 flex items-center gap-2 text-xs text-muted-foreground"><CheckCircle2 size={14} /> Ücretli AI bütçesi: ${d.ai_paid_budget} · harcanan ${d.ai_paid_spent}</div>
        </Section>
      </div>
    </div>
  );
}
