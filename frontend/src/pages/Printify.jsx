import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg, dt } from "../lib/api";
import { PageHeader, Section, Empty, Pill } from "../components/kit";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { RefreshCw, Search } from "lucide-react";

const TYPES = [["mug", "Kupa"], ["tshirt", "Tişört"], ["sweatshirt", "Sweatshirt"], ["sticker", "Sticker"], ["poster", "Poster"], ["tote", "Tote bag"]];

const Catalog = () => {
  const [q, setQ] = useState("mug");
  const [res, setRes] = useState(null);
  const [bp, setBp] = useState(null);
  const [prov, setProv] = useState(null);
  const [detail, setDetail] = useState(null);
  const search = () => api.get("/printify/catalog/blueprints", { params: { q } }).then((r) => setRes(r.data)).catch((e) => toast.error(errMsg(e)));
  const pick = (b) => { setBp(b); setDetail(null); api.get(`/printify/catalog/blueprints/${b.id}/providers`).then((r) => setProv(r.data)).catch((e) => toast.error(errMsg(e))); };
  const pickProv = (p) => api.get(`/printify/catalog/blueprints/${bp.id}/providers/${p.id}`).then((r) => setDetail({ ...r.data, provider: p })).catch((e) => toast.error(errMsg(e)));
  return (
    <Section title="Printify kataloğu" testId="catalog-section">
      <div className="flex gap-2">
        <Input data-testid="catalog-search-input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="mug, t-shirt, sticker…" />
        <Button data-testid="catalog-search-btn" onClick={search}><Search size={14} className="mr-1" />Ara</Button>
      </div>
      <p className="mt-2 text-[11px] text-muted-foreground">Katalog 7 gün, varyant/kargo 24 saat önbelleklenir (Printify katalog limiti: 100 istek/dk).</p>
      {res && (
        <div className="mt-4 grid gap-4 lg:grid-cols-3">
          <div className="max-h-96 space-y-1 overflow-y-auto">
            <div className="text-xs text-muted-foreground">{res.count} ürün</div>
            {res.items.map((b) => (
              <button key={b.id} onClick={() => pick(b)} data-testid={`blueprint-${b.id}`} className={`flex w-full items-center gap-2 rounded p-1.5 text-left text-xs hover:bg-muted ${bp?.id === b.id ? "bg-muted" : ""}`}>
                {b.image && <img src={b.image} alt="" className="h-8 w-8 rounded object-cover" />}<span className="flex-1">{b.title}</span><span className="font-mono text-muted-foreground">{b.id}</span>
              </button>
            ))}
          </div>
          <div className="max-h-96 space-y-1 overflow-y-auto">
            {prov?.map((p) => <button key={p.id} onClick={() => pickProv(p)} className="block w-full rounded p-1.5 text-left text-xs hover:bg-muted">{p.title} <span className="font-mono text-muted-foreground">#{p.id}</span></button>)}
          </div>
          <div className="text-xs">
            {detail && (
              <div className="space-y-2">
                <div className="font-semibold">{detail.provider.title}</div>
                <div>ABD kargo: {detail.us_shipping_first_cents != null ? `$${(detail.us_shipping_first_cents / 100).toFixed(2)} ilk / $${(detail.us_shipping_additional_cents / 100).toFixed(2)} ek` : "bilgi yok"} · {detail.handling}</div>
                <div className="text-muted-foreground">{detail.note}</div>
                <div className="max-h-60 overflow-y-auto font-mono">
                  {detail.variants.slice(0, 40).map((v) => <div key={v.id}>{v.id} · {v.title} · {v.placeholders.map((p) => `${p.position} ${p.width}×${p.height}`).join(", ")}</div>)}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </Section>
  );
};

export default function PrintifyPage() {
  const [products, setProducts] = useState([]);
  const [shops, setShops] = useState(null);
  const [settings, setSettings] = useState({});
  const [busy, setBusy] = useState(false);
  const [tpl, setTpl] = useState(null);
  const load = () => {
    api.get("/printify/products").then((r) => setProducts(r.data));
    api.get("/settings").then((r) => setSettings(r.data.values));
  };
  useEffect(load, []);
  const verify = () => api.post("/printify/verify").then((r) => { setShops(r.data.shops); toast.success("Printify token doğrulandı"); load(); }).catch((e) => toast.error(errMsg(e)));
  const choose = (id) => api.post("/printify/shop", { shop_id: id }).then(() => { toast.success("Mağaza seçildi"); load(); }).catch((e) => toast.error(errMsg(e)));
  const sync = async () => {
    setBusy(true);
    try { const r = await api.post("/printify/sync-products"); toast.success(`${r.data.synced} ürün senkronize edildi`); load(); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const saveTpl = async () => {
    try { await api.post("/templates/from-product", tpl); toast.success("Şablon kaydedildi"); setTpl(null); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="space-y-6">
      <PageHeader title="Printify & Katalog" sub="Mevcut ürünleriniz salt okunur senkronize edilir; hiçbir ürün değiştirilmez veya silinmez.">
        <Button variant="outline" onClick={verify} data-testid="printify-verify-btn">Token'ı doğrula</Button>
        <Button onClick={sync} disabled={busy || !settings.printify_shop_id} data-testid="printify-sync-btn"><RefreshCw size={14} className={`mr-1 ${busy ? "animate-spin" : ""}`} />Ürünleri senkronize et</Button>
      </PageHeader>
      <Section title="Mağaza" testId="printify-shop">
        <div className="text-sm">Seçili: <b data-testid="printify-shop-title">{settings.printify_shop_title || "—"}</b> {settings.printify_shop_channel && <Pill ok={settings.printify_shop_channel === "etsy"}>{settings.printify_shop_channel}</Pill>}
          <span className="ml-2 text-xs text-muted-foreground">Doğrulama: {dt(settings.printify_verified_at)}</span></div>
        {settings.printify_last_error && <div className="mt-1 text-xs text-destructive">{settings.printify_last_error}</div>}
        {shops && <div className="mt-3 flex flex-wrap gap-2">{shops.map((s) => <Button key={s.id} size="sm" variant="outline" onClick={() => choose(s.id)} data-testid={`shop-${s.id}`}>{s.title} · {s.sales_channel}</Button>)}</div>}
      </Section>
      <Section title={`Mevcut ürünler (${products.length})`} testId="printify-products">
        {products.length === 0 ? <Empty>Henüz senkronize edilmedi. Token'ı Bağlantılar ekranında girip doğrulayın.</Empty> : (
          <div className="grid gap-2 md:grid-cols-2">
            {products.map((p) => (
              <div key={p.id} className="flex items-center gap-3 rounded border p-2" data-testid={`printify-product-${p.id}`}>
                {p.image ? <img src={p.image} alt="" className="h-14 w-14 rounded object-cover" /> : <div className="h-14 w-14 rounded bg-muted" />}
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium">{p.title}</div>
                  <div className="font-mono text-[11px] text-muted-foreground">BP {p.blueprint_id} · PP {p.print_provider_id} · {p.variants_enabled} varyant · {p.external_id ? "Etsy'de yayında" : "taslak"}</div>
                </div>
                <Button size="sm" variant="outline" onClick={() => setTpl({ product_id: p.id, name: "Ana Kupa Şablonu", product_type: "mug", make_default: true })} data-testid={`make-template-${p.id}`}>Şablon yap</Button>
              </div>
            ))}
          </div>
        )}
      </Section>
      <Catalog />
      <Dialog open={!!tpl} onOpenChange={() => setTpl(null)}>
        <DialogContent data-testid="template-dialog">
          <DialogHeader><DialogTitle>Ürünü şablon olarak kaydet</DialogTitle></DialogHeader>
          {tpl && (
            <div className="space-y-3">
              <Input data-testid="template-name-input" value={tpl.name} onChange={(e) => setTpl({ ...tpl, name: e.target.value })} />
              <select data-testid="template-type-select" value={tpl.product_type} onChange={(e) => setTpl({ ...tpl, product_type: e.target.value })} className="w-full rounded-md border bg-background p-2 text-sm">
                {TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
              <p className="text-xs text-muted-foreground">Blueprint, üretici, varyantlar, baskı alanı ölçüsü, X/Y/ölçek/açı, üretim maliyeti ve ABD kargo Printify'dan okunur. Bu tür için varsayılan şablon olur.</p>
            </div>
          )}
          <DialogFooter><Button onClick={saveTpl} data-testid="template-save-btn">Kaydet</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
