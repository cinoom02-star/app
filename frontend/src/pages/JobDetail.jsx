import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg, fileUrl, dt } from "../lib/api";
import { PageHeader, Section, StatusBadge, Empty, Pill } from "../components/kit";
import { Button } from "../components/ui/button";
import { Checkbox } from "../components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { Pause, Play, X, RotateCcw, Send, Ban, AlertTriangle } from "lucide-react";

const Thumb = ({ item, name, label }) =>
  item.files?.[name] ? (
    <a href={fileUrl(item.id, item.files[name])} target="_blank" rel="noreferrer" className="block">
      <img src={fileUrl(item.id, item.files[name])} alt={label} className={`aspect-square w-full rounded border object-contain ${name === "print" ? "bg-white" : ""}`} />
      <div className="mt-1 text-[10px] text-muted-foreground">{label}</div>
    </a>
  ) : null;

const ItemDetail = ({ item, onClose }) => (
  <Dialog open={!!item} onOpenChange={onClose}>
    <DialogContent className="max-h-[90vh] max-w-4xl overflow-y-auto" data-testid="item-detail-dialog">
      {item && (
        <>
          <DialogHeader><DialogTitle className="pr-6">#{item.idx + 1} · {item.seo?.title || item.concept?.quote}</DialogTitle></DialogHeader>
          <div className="grid grid-cols-3 gap-3 sm:grid-cols-6">
            <Thumb item={item} name="print" label="Baskı dosyası" />
            <Thumb item={item} name="cover" label="Kapak" />
            <Thumb item={item} name="lifestyle" label="Lifestyle" />
            <Thumb item={item} name="pin" label="Pinterest" />
            <Thumb item={item} name="square" label="Kare" />
            <Thumb item={item} name="story" label="Hikâye" />
          </div>
          {item.mockups?.length > 0 && (
            <div><div className="mb-1 text-xs font-semibold">Printify gerçek mockup'ları</div>
              <div className="flex gap-2 overflow-x-auto">{item.mockups.map((m, i) => <img key={i} src={m.src} alt="mockup" className="h-24 rounded border" />)}</div></div>
          )}
          <div className="grid gap-4 text-sm md:grid-cols-2">
            <div>
              <div className="text-xs font-semibold uppercase text-muted-foreground">Konsept</div>
              <p>{item.concept?.concept_tr}</p>
              <p className="mt-1 text-xs text-muted-foreground">Kitle: {item.concept?.audience} · Font: {item.concept?.font_style} · Motif: {item.concept?.motif}</p>
              {item.seo?.tags && <><div className="mt-3 text-xs font-semibold uppercase text-muted-foreground">13 etiket</div>
                <div className="flex flex-wrap gap-1">{item.seo.tags.map((t) => <span key={t} className="rounded border px-1.5 py-0.5 font-mono text-[11px]">{t}</span>)}</div></>}
              {item.seo?.description && <><div className="mt-3 text-xs font-semibold uppercase text-muted-foreground">Açıklama</div><p className="whitespace-pre-line text-xs">{item.seo.description}</p></>}
            </div>
            <div>
              <div className="text-xs font-semibold uppercase text-muted-foreground">Kalite kontrol</div>
              {(item.qc?.checks || item.qc?.print_checks || []).map((c) => <div key={c.name} className="flex justify-between gap-2 text-xs"><span>{c.name}</span><Pill ok={c.ok}>{c.ok ? "OK" : "SORUN"}</Pill></div>)}
              <div className="mt-3 text-xs font-semibold uppercase text-muted-foreground">Fiyatlandırma (tahmini)</div>
              {(item.pricing?.variants || []).map((v) => (
                <div key={v.variant_id} className="mt-1 rounded border p-2 font-mono text-xs">
                  {v.title}: satış ${v.chosen_price} · net ${v.net_profit} · marj %{v.net_margin_pct} · başabaş ${v.breakeven_price}
                  {v.missing?.map((m) => <div key={m} className="text-[hsl(var(--warn))]">{m}</div>)}
                  {v.warnings?.map((m) => <div key={m} className="text-[hsl(var(--warn))]">{m}</div>)}
                </div>
              ))}
              {item.printify_product_id && <div className="mt-2 font-mono text-xs">Printify ürün: {item.printify_product_id}</div>}
              {item.etsy_url && <a className="mt-1 block text-xs text-primary" href={item.etsy_url} target="_blank" rel="noreferrer">Etsy ilanı →</a>}
            </div>
          </div>
        </>
      )}
    </DialogContent>
  </Dialog>
);

export default function JobDetail() {
  const { id } = useParams();
  const [job, setJob] = useState(null);
  const [sel, setSel] = useState([]);
  const [preview, setPreview] = useState(null);
  const [open, setOpen] = useState(null);
  const load = useCallback(() => api.get(`/jobs/${id}`).then((r) => setJob(r.data)), [id]);
  useEffect(() => {
    load();
    const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, [load]);
  const act = (a) => api.post(`/jobs/${id}/control/${a}`).then(() => { toast.success("Güncellendi"); load(); }).catch((e) => toast.error(errMsg(e)));
  const itemAct = (iid, a) => api.post(`/items/${iid}/${a}`).then(() => { toast.success("Güncellendi"); load(); }).catch((e) => toast.error(errMsg(e)));
  const openPreview = () => api.post(`/jobs/${id}/publish-preview`, { item_ids: sel }).then((r) => setPreview(r.data)).catch((e) => toast.error(errMsg(e)));
  const publish = async () => {
    try {
      const r = await api.post(`/jobs/${id}/publish`, { item_ids: preview.publishable, confirm_cost: true });
      toast.success(`${r.data.published.length} ürün yayına gönderildi`);
      if (r.data.failed.length) toast.error(`${r.data.failed.length} ürün başarısız`);
      setPreview(null); setSel([]); load();
    } catch (e) { toast.error(errMsg(e)); }
  };
  if (!job) return <div className="text-muted-foreground">Yükleniyor…</div>;
  const approvable = job.items.filter((i) => i.status === "awaiting_approval");
  return (
    <div className="space-y-6">
      <PageHeader title={`Görev #${job.id}`} sub={job.command}>
        <StatusBadge status={job.status} testId="job-status" />
        {job.status === "running" && <Button size="sm" variant="outline" onClick={() => act("pause")} data-testid="job-pause-btn"><Pause size={14} className="mr-1" />Duraklat</Button>}
        {["paused", "error"].includes(job.status) && <Button size="sm" variant="outline" onClick={() => act("resume")} data-testid="job-resume-btn"><Play size={14} className="mr-1" />Devam</Button>}
        {!["completed", "cancelled"].includes(job.status) && <Button size="sm" variant="outline" onClick={() => act("cancel")} data-testid="job-cancel-btn"><X size={14} className="mr-1" />İptal</Button>}
      </PageHeader>
      {job.error && <div data-testid="job-error" className="flex gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm"><AlertTriangle size={16} className="mt-0.5 shrink-0 text-destructive" />{job.error}</div>}
      <div className="grid gap-4 md:grid-cols-3">
        <Section title="CEO analizi" testId="job-parsed">
          {job.parsed?.count ? (
            <div className="space-y-1 text-sm"><div>{job.parsed.summary_tr}</div>
              <div className="font-mono text-xs text-muted-foreground">{job.parsed.count} × {job.parsed.product_type} · {job.parsed.theme}</div></div>
          ) : <Empty>Bekleniyor</Empty>}
        </Section>
        <Section title="Pazar araştırması" testId="job-research" className="md:col-span-2">
          {job.research?.insights_tr ? (
            <div className="space-y-2 text-sm">
              <div className="text-[11px] text-[hsl(var(--warn))]">{job.research.data_basis}</div>
              <ul className="list-disc space-y-1 pl-5">{job.research.insights_tr.slice(0, 4).map((x) => <li key={x}>{x}</li>)}</ul>
              {job.research.price_hint && <div className="font-mono text-xs">Fiyat aralığı (tahmin): ${job.research.price_hint.min}–${job.research.price_hint.max}</div>}
            </div>
          ) : <Empty>Bekleniyor</Empty>}
        </Section>
      </div>
      <Section title={`Ürünler (${job.items.length}/${job.total || "?"})`} testId="job-items"
        right={approvable.length > 0 && (
          <div className="flex items-center gap-2">
            <Button size="sm" variant="outline" onClick={() => setSel(sel.length ? [] : approvable.map((i) => i.id))} data-testid="select-all-approvable">{sel.length ? "Seçimi kaldır" : `Onay bekleyenleri seç (${approvable.length})`}</Button>
            <Button size="sm" disabled={!sel.length} onClick={openPreview} data-testid="publish-preview-btn"><Send size={14} className="mr-1" />Yayın önizleme</Button>
          </div>
        )}>
        {job.items.length === 0 ? <Empty>Konseptler hazırlanıyor…</Empty> : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {job.items.map((i) => (
              <div key={i.id} data-testid={`item-card-${i.idx}`} className="card-k flex flex-col gap-3 p-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {i.status === "awaiting_approval" && <Checkbox data-testid={`item-select-${i.idx}`} checked={sel.includes(i.id)} onCheckedChange={(c) => setSel(c ? [...sel, i.id] : sel.filter((x) => x !== i.id))} />}
                    <span className="font-mono text-xs text-muted-foreground">#{i.idx + 1}</span>
                  </div>
                  <StatusBadge status={i.status} testId={`item-status-${i.idx}`} />
                </div>
                <button onClick={() => setOpen(i)} className="text-left" data-testid={`item-open-${i.idx}`}>
                  <div className="grid grid-cols-3 gap-1.5">
                    {["print", "cover", "lifestyle"].map((n) => i.files?.[n] ? <img key={n} src={fileUrl(i.id, i.files[n])} alt={n} className={`aspect-square w-full rounded object-contain ${n === "print" ? "bg-white" : ""}`} /> : <div key={n} className="aspect-square rounded bg-muted" />)}
                  </div>
                  <div className="mt-2 line-clamp-2 text-sm font-semibold">{i.seo?.title || `“${i.concept?.quote}”`}</div>
                </button>
                {i.pricing?.variants?.[0] && <div className="font-mono text-xs text-muted-foreground">${i.pricing.variants[0].chosen_price} · net ${i.pricing.variants[0].net_profit}{!i.pricing.complete && " · eksik veri"}</div>}
                {i.needs_review && <div className="text-xs text-[hsl(var(--warn))]">İnsan incelemesi gerekli</div>}
                {i.error && <div className="text-xs text-destructive" data-testid={`item-error-${i.idx}`}>{i.error}</div>}
                <div className="mt-auto flex gap-2">
                  {["error", "cancelled"].includes(i.status) && <Button size="sm" variant="outline" onClick={() => itemAct(i.id, "retry")} data-testid={`item-retry-${i.idx}`}><RotateCcw size={13} className="mr-1" />Tekrar dene</Button>}
                  {i.status === "awaiting_approval" && <Button size="sm" variant="ghost" onClick={() => itemAct(i.id, "reject")} data-testid={`item-reject-${i.idx}`}><Ban size={13} className="mr-1" />Reddet</Button>}
                </div>
              </div>
            ))}
          </div>
        )}
        <div className="mt-3 text-[11px] text-muted-foreground">Son güncelleme: {dt(new Date().toISOString())}</div>
      </Section>
      <ItemDetail item={open} onClose={() => setOpen(null)} />
      <Dialog open={!!preview} onOpenChange={() => setPreview(null)}>
        <DialogContent data-testid="publish-dialog">
          <DialogHeader><DialogTitle>Yayın onayı — ücretli işlem</DialogTitle></DialogHeader>
          {preview && (
            <div className="space-y-3 text-sm">
              <div className="rounded-md border p-3 font-mono">{preview.publishable.length} ürün × ${preview.listing_fee_each_usd} = <b data-testid="publish-total-cost">${preview.total_cost_usd}</b> Etsy ilan ücreti</div>
              {!preview.channel_ok && <div className="text-destructive">Printify mağazası Etsy'ye bağlı değil (kanal: {preview.sales_channel || "yok"}). Yayın yapılamaz.</div>}
              {preview.blocked.map((b) => <div key={b.id} className="text-xs text-[hsl(var(--warn))]">#{b.id}: {b.reason}</div>)}
              <p className="text-xs text-muted-foreground">{preview.note}</p>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setPreview(null)}>Vazgeç</Button>
            <Button data-testid="publish-confirm-btn" disabled={!preview?.publishable.length || !preview?.channel_ok} onClick={publish}>Maliyeti onaylıyorum, yayınla</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
