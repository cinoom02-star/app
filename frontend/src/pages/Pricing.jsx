import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg, dt } from "../lib/api";
import { PageHeader, Section, Pill } from "../components/kit";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Switch } from "../components/ui/switch";

const FIELDS = [
  ["production_cost", "Printify üretim maliyeti ($)", "5.60"], ["printify_shipping", "Printify ABD kargo ($)", "6.69"],
  ["shipping_charged", "Müşteriden alınan kargo ($)", "6.69"], ["price", "Satış fiyatı ($, boş = öneri)", ""],
  ["discount_pct", "İndirim / kupon (%)", "0"], ["etsy_ads_per_sale", "Etsy Ads / satış ($)", "0"],
  ["image_cost", "Görsel üretim maliyeti ($)", "0"], ["competitor_min", "Rakip min. fiyat ($)", ""], ["competitor_max", "Rakip maks. fiyat ($)", ""],
];

const Calculator = () => {
  const [f, setF] = useState(Object.fromEntries(FIELDS.map(([k, , d]) => [k, d])));
  const [off, setOff] = useState(false);
  const [r, setR] = useState(null);
  const calc = () => api.post("/pricing/calculate", { ...f, offsite_ads: off }).then((x) => setR(x.data)).catch((e) => toast.error(errMsg(e)));
  return (
    <Section title="Kâr hesaplayıcı (Decimal)" testId="pricing-calculator">
      <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr]">
        <div className="grid grid-cols-2 gap-3">
          {FIELDS.map(([k, l]) => (
            <label key={k} className="text-xs text-muted-foreground">{l}
              <Input data-testid={`calc-${k}`} className="mt-1 font-mono" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} />
            </label>
          ))}
          <label className="col-span-2 flex items-center gap-2 text-sm"><Switch data-testid="calc-offsite" checked={off} onCheckedChange={setOff} />Offsite Ads ile gelen satış senaryosu</label>
          <Button className="col-span-2" onClick={calc} data-testid="calc-submit-btn">Hesapla</Button>
        </div>
        {r ? (
          <div data-testid="calc-result" className="space-y-3">
            <div className="grid grid-cols-3 gap-2">
              {[["Başabaş", r.breakeven_price], ["Min. kârlı fiyat", r.min_profitable_price], ["Önerilen", r.recommended_price], ["Kargo dahil müşteri", r.customer_price_with_shipping],
                ["Tahmini net kâr", r.net_profit], ["Net marj %", r.net_margin_pct], ["Maks. indirim %", r.max_discount_pct], ["Maks. reklam/satış", r.max_ad_spend_per_sale], ["Kullanılan fiyat", r.price]].map(([l, v]) => (
                <div key={l} className="rounded border p-2"><div className="text-[10px] uppercase text-muted-foreground">{l}</div><div className="font-mono text-lg">{v}</div></div>
              ))}
            </div>
            <Pill ok={r.meets_min_profit}>{r.meets_min_profit ? `Min. ${r.min_profit} USD kâr sağlanıyor` : "Minimum kâr sağlanmıyor — satışa açılmaz"}</Pill>
            {r.missing.map((m) => <div key={m} className="text-xs text-[hsl(var(--warn))]">Eksik: {m}</div>)}
            {r.warnings.map((m) => <div key={m} className="text-xs text-destructive">{m}</div>)}
            <div className="divide-y rounded border text-xs">{r.breakdown.map((b) => <div key={b.label} className="flex justify-between p-1.5"><span>{b.label}</span><span className="font-mono">${b.amount}</span></div>)}</div>
            <p className="text-[11px] text-muted-foreground">{r.assumptions}</p>
          </div>
        ) : <div className="text-sm text-muted-foreground">Değerleri girip hesaplayın.</div>}
      </div>
    </Section>
  );
};

const FeeRow = ({ fee, reload }) => {
  const [v, setV] = useState(fee.value);
  const save = (body) => api.put(`/fees/${fee.id}`, body).then(() => { toast.success("Kaydedildi"); reload(); }).catch((e) => toast.error(errMsg(e)));
  return (
    <tr className="border-t text-xs" data-testid={`fee-row-${fee.key}`}>
      <td className="py-2 pr-2"><div className="font-medium">{fee.label}</div><div className="text-muted-foreground">{fee.applies_to}</div></td>
      <td className="pr-2"><div className="flex items-center gap-1"><Input className="h-8 w-20 font-mono" value={v} onChange={(e) => setV(e.target.value)} /><span>{fee.unit === "percent" ? "%" : fee.unit}</span></div></td>
      <td className="pr-2">{fee.source_url ? <a href={fee.source_url} target="_blank" rel="noreferrer" className="text-primary">kaynak</a> : "—"}<div className="text-muted-foreground">{fee.effective_date}</div></td>
      <td className="pr-2"><Switch checked={fee.enabled} onCheckedChange={(c) => save({ enabled: c })} /></td>
      <td><button onClick={() => save({ verified_by_user: !fee.verified_by_user })}><Pill ok={fee.verified_by_user}>{fee.verified_by_user ? "doğrulandı" : "doğrulanmadı"}</Pill></button></td>
      <td><Button size="sm" variant="outline" onClick={() => save({ value: v })}>Kaydet</Button></td>
    </tr>
  );
};

export default function Pricing() {
  const [fees, setFees] = useState([]);
  const [s, setS] = useState({});
  const [rate, setRate] = useState("");
  const load = () => {
    api.get("/fees").then((r) => setFees(r.data));
    api.get("/settings").then((r) => { setS(r.data.values); setRate(r.data.values.usd_try_rate || ""); });
  };
  useEffect(load, []);
  const fx = () => api.post("/pricing/fx").then(() => { toast.success("Kur güncellendi"); load(); }).catch((e) => toast.error(errMsg(e)));
  const saveRate = () => api.put("/settings", { values: { usd_try_rate: rate, usd_try_source: "manuel", usd_try_date: new Date().toISOString() } }).then(load).catch((e) => toast.error(errMsg(e)));
  return (
    <div className="space-y-6">
      <PageHeader title="Kâr Merkezi" sub="Türkiye satıcı ücretleri (ABD ücretleriyle karıştırılmaz). Tüm hesaplar tahmini; kesin kâr yalnızca gerçek sipariş verisiyle." />
      <Section title="USD/TRY kuru" testId="fx-section">
        <div className="flex flex-wrap items-center gap-2">
          <Input data-testid="fx-rate-input" className="w-32 font-mono" value={rate} onChange={(e) => setRate(e.target.value)} placeholder="ör. 42.10" />
          <Button variant="outline" onClick={saveRate} data-testid="fx-save-btn">Manuel kaydet</Button>
          <Button onClick={fx} data-testid="fx-fetch-btn">Güncel kuru çek (ücretsiz)</Button>
          <span className="text-xs text-muted-foreground">Kaynak: {s.usd_try_source || "—"} · {s.usd_try_date ? s.usd_try_date.slice(0, 25) : "—"}</span>
        </div>
      </Section>
      <Calculator />
      <Section title="Ücret tablosu (Etsy · Türkiye)" testId="fees-table">
        <div className="overflow-x-auto">
          <table className="w-full text-left"><thead className="text-[11px] uppercase text-muted-foreground"><tr><th>Kalem</th><th>Değer</th><th>Kaynak / tarih</th><th>Aktif</th><th>Durum</th><th /></tr></thead>
            <tbody>{fees.map((f) => <FeeRow key={f.id} fee={f} reload={load} />)}</tbody></table>
        </div>
        <p className="mt-3 text-[11px] text-muted-foreground">Etsy ücretlerine KDV uygulanır (VAT ID yoksa). Son güncelleme: {dt(fees[0]?.updated_at)}. Resmi sayfadan doğrulayıp “doğrulandı” olarak işaretleyin.</p>
      </Section>
    </div>
  );
}
