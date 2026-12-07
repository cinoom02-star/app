import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { PageHeader, Section, Empty, Pill } from "../components/kit";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";

const TplCard = ({ t, reload }) => {
  const [ship, setShip] = useState(t.shipping_first_cents ?? "");
  const [pricing, setPricing] = useState(null);
  useEffect(() => { api.get(`/pricing/template/${t.id}`).then((r) => setPricing(r.data)).catch(() => {}); }, [t]);
  const save = () => api.patch(`/templates/${t.id}`, { shipping_first_cents: ship === "" ? null : Number(ship) }).then(() => { toast.success("Kaydedildi"); reload(); }).catch((e) => toast.error(errMsg(e)));
  const def = () => api.post(`/templates/${t.id}/default`).then(reload);
  const del = () => window.confirm("Yerel şablon silinsin mi? (Printify ürünü etkilenmez)") && api.delete(`/templates/${t.id}`).then(reload).catch((e) => toast.error(errMsg(e)));
  const ph = t.placeholders.find((p) => p.position === t.print_position) || t.placeholders[0];
  return (
    <Section testId={`template-${t.id}`} title={<span>{t.name} {t.is_default && <Pill ok>VARSAYILAN</Pill>}</span>}
      right={<div className="flex gap-2">{!t.is_default && <Button size="sm" variant="outline" onClick={def}>Varsayılan yap</Button>}<Button size="sm" variant="ghost" onClick={del}>Sil</Button></div>}>
      <div className="grid gap-4 text-sm md:grid-cols-3">
        <dl className="grid grid-cols-2 gap-1 text-xs">
          <dt className="text-muted-foreground">Tür</dt><dd>{t.product_type}</dd>
          <dt className="text-muted-foreground">Blueprint</dt><dd className="font-mono">{t.blueprint_id} · {t.blueprint_title}</dd>
          <dt className="text-muted-foreground">Üretici</dt><dd className="font-mono">{t.print_provider_id} · {t.print_provider_title}</dd>
          <dt className="text-muted-foreground">Kapasite / renk</dt><dd>{t.capacity || "—"} / {t.color || "—"}</dd>
          <dt className="text-muted-foreground">Baskı alanı</dt><dd className="font-mono">{t.print_position} {ph ? `${ph.width}×${ph.height}px` : "bilinmiyor"}</dd>
          <dt className="text-muted-foreground">Yerleşim</dt><dd className="font-mono">x {t.x} · y {t.y} · ölçek {t.scale} · açı {t.angle}</dd>
          <dt className="text-muted-foreground">Kaynak ürün</dt><dd className="truncate font-mono">{t.source_product_id}</dd>
        </dl>
        <div className="text-xs">
          <div className="font-semibold">Varyantlar ({t.variants.length})</div>
          {t.variants.map((v) => <div key={v.id} className="font-mono">{v.id} · {v.title} · maliyet {v.cost_cents != null ? `$${(v.cost_cents / 100).toFixed(2)}` : "?"}</div>)}
          <div className="mt-3 flex items-center gap-2">
            <span>ABD kargo (cent):</span>
            <Input data-testid={`template-ship-${t.id}`} className="h-8 w-24 font-mono" value={ship} onChange={(e) => setShip(e.target.value)} />
            <Button size="sm" variant="outline" onClick={save}>Kaydet</Button>
          </div>
          <div className="text-muted-foreground">API'den: {t.handling_days}</div>
        </div>
        <div className="text-xs">
          <div className="font-semibold">Fiyatlandırma (tahmini)</div>
          {pricing?.variants.map((v) => (
            <div key={v.variant_id} className="mt-1 rounded border p-2 font-mono">
              önerilen ${v.recommended_price} · başabaş ${v.breakeven_price} · net ${v.net_profit}
              {v.missing.map((m) => <div key={m} className="text-[hsl(var(--warn))]">{m}</div>)}
            </div>
          ))}
          {pricing && !pricing.shipping_known && <div className="text-[hsl(var(--warn))]">Kargo maliyeti bilinmiyor</div>}
        </div>
      </div>
    </Section>
  );
};

export default function Templates() {
  const [list, setList] = useState(null);
  const load = () => api.get("/templates").then((r) => setList(r.data));
  useEffect(() => { load(); }, []);
  return (
    <div className="space-y-6">
      <PageHeader title="Ürün Şablonları" sub="Yeni ürünler daima varsayılan şablonu kullanır; sen değiştirmedikçe farklı model veya üreticiye geçilmez." />
      {!list ? "Yükleniyor…" : list.length === 0 ? <Empty testId="templates-empty">Şablon yok. <Link to="/printify" className="text-primary">Printify</Link> ekranında mevcut kupanı seçip “Şablon yap” de.</Empty> : list.map((t) => <TplCard key={t.id} t={t} reload={load} />)}
    </div>
  );
}
