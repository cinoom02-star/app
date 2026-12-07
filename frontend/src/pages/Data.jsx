import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg, dt } from "../lib/api";
import { PageHeader, Section, Empty } from "../components/kit";
import { Button } from "../components/ui/button";

const KINDS = [
  ["etsy_stats", "Etsy Stats (tarih, visits, views, clicks, favorites, orders, revenue)"],
  ["etsy_orders", "Etsy satılan siparişler CSV (EtsySoldOrders)"],
  ["keywords", "Anahtar kelime CSV (eRank / EverBee dışa aktarımı)"],
];

export default function DataPage() {
  const [list, setList] = useState([]);
  const [kind, setKind] = useState("etsy_stats");
  const [file, setFile] = useState(null);
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => api.get("/imports").then((r) => setList(r.data));
  useEffect(() => { load(); }, []);
  const upload = async () => {
    const fd = new FormData();
    fd.append("kind", kind);
    fd.append("file", file);
    try { const r = await api.post("/imports/csv", fd); toast.success(`${r.data.imported} satır içe aktarıldı`); load(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  const sync = (path, label) => api.post(path).then((r) => toast.success(`${label}: ${r.data.synced} kayıt`)).catch((e) => toast.error(errMsg(e)));
  const analyze = async () => {
    setBusy(true);
    try { const r = await api.post("/performance/analyze"); setRes(r.data); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-6">
      <PageHeader title="Veri & Performans" sub="Etsy Stats API'de bulunmayan veriler CSV ile aktarılır. Scraping yapılmaz.">
        <Button variant="outline" onClick={() => sync("/printify/sync-orders", "Printify siparişleri")} data-testid="sync-printify-orders">Printify siparişlerini çek</Button>
        <Button variant="outline" onClick={() => sync("/etsy/sync-orders", "Etsy siparişleri")} data-testid="sync-etsy-orders">Etsy siparişlerini çek</Button>
      </PageHeader>
      <Section title="CSV içe aktar" testId="csv-import">
        <div className="flex flex-wrap items-center gap-3">
          <select data-testid="csv-kind-select" value={kind} onChange={(e) => setKind(e.target.value)} className="rounded border bg-background p-2 text-sm">
            {KINDS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </select>
          <input data-testid="csv-file-input" type="file" accept=".csv" onChange={(e) => setFile(e.target.files[0])} className="text-sm" />
          <Button onClick={upload} disabled={!file} data-testid="csv-upload-btn">Yükle</Button>
        </div>
        <div className="mt-4 space-y-1 text-xs">
          {list.length === 0 ? <Empty>Henüz içe aktarma yok.</Empty> : list.map((l) => <div key={l.kind + l.source} className="font-mono">{l.kind} · {l.source} · {l.rows} satır · {dt(l.imported_at)}</div>)}
        </div>
      </Section>
      <Section title="Performans ajanı" testId="performance-section" right={<Button onClick={analyze} disabled={busy} data-testid="analyze-btn">{busy ? "Analiz ediliyor…" : "Gerçek veriyle analiz et"}</Button>}>
        {!res ? <p className="text-sm text-muted-foreground">Gösterim az → SEO/talep · Gösterim yüksek, tıklama az → kapak & başlık · Tıklama yüksek, sipariş az → fiyat, kargo, güven · Sipariş var, kâr düşük → maliyet & reklam.</p> :
          res.status === "no_data" ? <div data-testid="analysis-no-data" className="text-sm text-[hsl(var(--warn))]">{res.message}</div> : (
            <div className="space-y-3 text-sm" data-testid="analysis-result">
              <div>{res.summary_tr} <span className="text-xs text-muted-foreground">(güven: {res.confidence})</span></div>
              {res.rules.map((r) => <div key={r} className="text-xs">• {r}</div>)}
              {res.recommendations.map((r) => <div key={r.title} className="rounded border p-2"><b>{r.title}</b><div className="text-xs">{r.why}</div><div className="text-xs text-primary">{r.action}</div></div>)}
              <div className="text-xs text-muted-foreground">{res.approval_note}</div>
            </div>
          )}
      </Section>
    </div>
  );
}
