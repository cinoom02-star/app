import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg, fileUrl } from "../lib/api";
import { PageHeader, Section, Empty } from "../components/kit";
import { Button } from "../components/ui/button";
import { Copy, Wand2 } from "lucide-react";

const copy = (t) => navigator.clipboard.writeText(t || "").then(() => toast.success("Kopyalandı"));

const Field = ({ label, value }) => value ? (
  <div className="text-xs"><div className="flex items-center justify-between"><span className="font-semibold uppercase text-muted-foreground">{label}</span>
    <button onClick={() => copy(Array.isArray(value) ? value.join(" ") : value)}><Copy size={12} /></button></div>
    <p className="mt-0.5 whitespace-pre-line">{Array.isArray(value) ? value.join(" ") : value}</p></div>
) : null;

const Pack = ({ row, reload }) => {
  const [busy, setBusy] = useState(false);
  const [show, setShow] = useState(false);
  const gen = async () => {
    setBusy(true);
    try { await api.post(`/items/${row.item_id}/marketing`); toast.success("İçerik paketi hazır"); reload(); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <div className="card-k grid gap-3 p-3 md:grid-cols-[120px_1fr]" data-testid={`pin-pack-${row.item_id}`}>
      <img src={fileUrl(row.item_id, "pin.jpg")} alt="pin" className="w-full rounded border" />
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-sm font-semibold">{row.title}</div>
          <div className="font-mono text-xs text-muted-foreground">{row.date} · {row.slot}{row.board ? ` · ${row.board}` : ""}</div>
        </div>
        {!row.published && <div className="text-[11px] text-[hsl(var(--warn))]">Henüz yayınlanmadı — Pin bağlantısı yayından sonra gerçek Etsy URL'si olur.</div>}
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={gen} disabled={busy} data-testid={`pack-generate-${row.item_id}`}><Wand2 size={13} className="mr-1" />{busy ? "Üretiliyor…" : row.has_pack ? "Yeniden üret" : "İçerik paketi üret"}</Button>
          {["pin.jpg", "square.jpg", "story.jpg"].map((n) => <a key={n} href={fileUrl(row.item_id, n)} download className="rounded border px-2 py-1 text-xs hover:bg-muted">{n}</a>)}
          {row.has_pack && <Button size="sm" variant="ghost" onClick={() => setShow(!show)} data-testid={`pack-toggle-${row.item_id}`}>{show ? "Gizle" : "Metinleri göster"}</Button>}
        </div>
        {show && <PackText m={row.marketing} />}
      </div>
    </div>
  );
};

const PackText = ({ m }) => {
  if (!m) return null;
  return (
    <div className="grid gap-2 rounded border p-2 md:grid-cols-2">
      <Field label="Pin başlığı" value={m.pin_title} /><Field label="Pin açıklaması" value={m.pin_description} />
      <Field label="Alt metin" value={m.alt_text} /><Field label="Bağlantı" value={m.link || m.link_note} />
      <Field label="Instagram" value={m.instagram_caption} /><Field label="Facebook" value={m.facebook_post} />
      <Field label="Hashtag" value={m.hashtags} /><Field label="Reels / Shorts senaryosu" value={m.reel_script} />
    </div>
  );
};

export default function Marketing() {
  const [s, setS] = useState(null);
  const load = () => api.get("/marketing/schedule").then((r) => setS(r.data));
  useEffect(() => { load(); }, []);
  return (
    <div className="space-y-6">
      <PageHeader title="Pinterest & Sosyal" sub="Organik içerik. Sahte takipçi, favori, yorum veya bot trafiği yok. Pinterest API bağlı değil: manuel paylaşım paketi hazırlanır." />
      {s && (
        <Section title={`Paylaşım takvimi · günde ${s.per_day} Pin (ABD saatleri)`} testId="pin-schedule">
          <p className="mb-3 text-xs text-muted-foreground">{s.pinterest_api} Günlük Pin hedefini Bağlantılar & Bütçe ekranından değiştirebilirsin.</p>
          {s.schedule.length === 0 ? <Empty>Mockup'ı hazır ürün yok. Ürün üretimi tamamlanınca 1000×1500 Pin görselleri burada listelenir.</Empty> : (
            <div className="space-y-3">{s.schedule.map((r) => <Pack key={r.item_id} row={r} reload={load} />)}</div>
          )}
        </Section>
      )}
      <Section title="Reklam planlama" testId="ads-planning">
        <p className="text-sm text-muted-foreground">Varsayılan reklam bütçesi 0 USD. Reklam asla otomatik başlatılmaz. Her ürünün “Maks. reklam/satış” değeri Kâr Merkezi'nde hesaplanır; bu tutarı aşan kampanyalar minimum kâr hedefini bozar. Etsy Ads, Pinterest Ads ve Meta Ads API entegrasyonu henüz geliştirilmedi — kampanyaları ilgili panelden elle açın.</p>
      </Section>
    </div>
  );
}
