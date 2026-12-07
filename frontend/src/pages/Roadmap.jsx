import { PageHeader, Section, Pill } from "../components/kit";

const GROUPS = [
  ["Çalışıyor (test edildi)", true, ["Yönetici girişi (bcrypt + JWT)", "Şifreli anahtar saklama", "Printify token doğrulama, mağaza, ürün senkronu (salt okunur)", "Printify katalog / varyant / baskı alanı / ABD kargo (önbellekli)", "Mevcut üründen şablon kaydetme", "Decimal kâr motoru (Türkiye ücretleri, KDV, Offsite Ads, indirim)", "Kalıcı görev kuyruğu (duraklat / devam / iptal / tekrar dene)", "Programatik tipografi baskı dosyası + doğrulama", "Kapak, lifestyle, Pinterest, kare, hikâye görselleri (gerçek mockup üzerinde)", "Günlük Türkçe sabah raporu", "CSV içe aktarma (Etsy Stats, siparişler, anahtar kelime)"]],
  ["Kullanıcı bağlantısı bekliyor", null, ["Gemini metin üretimi (anahtar + model)", "Ollama yerel model", "Printify taslak ürün oluşturma ve mockup alma (token + şablon)", "Printify üzerinden Etsy yayını (Etsy'ye bağlı Printify mağazası)", "Etsy OAuth: ilan/sipariş senkronu (Etsy uygulama onayı)"]],
  ["Henüz geliştirilmedi", false, ["Pinterest API ile otomatik Pin ve Analytics", "Instagram / Facebook / TikTok API yayını", "FFmpeg Reels/Shorts videosu (motor hazır, FFmpeg kurulumu ve arayüz bekliyor)", "ComfyUI yerel görsel üretimi", "Gemini görsel üretimi (opsiyonel, ücretli olabilir)", "Manuel tasarım dosyası yükleme", "Etsy Ads / Pinterest Ads / Meta Ads API", "Özel görselleri Etsy ilanına API ile ekleme", "Alternatif POD (Printful, Gelato, Gooten, CustomCat)", "Yeni pazaryerleri (Amazon, eBay, Shopify, WooCommerce, TikTok Shop, Walmart, Redbubble, TeePublic)", "Alembic migration dosyaları (şu an create_all)", "PostgreSQL ile test", "Rakip ilan verisinin izinli API ile çekilmesi"]],
];

export default function Roadmap() {
  return (
    <div className="space-y-6">
      <PageHeader title="Yol Haritası" sub="Hiçbir özellik çalışıyormuş gibi gösterilmez. Durumlar dürüstçe ayrılmıştır." />
      <div className="grid gap-4 lg:grid-cols-3">
        {GROUPS.map(([title, ok, items]) => (
          <Section key={title} title={title} testId={`roadmap-${ok === true ? "done" : ok === false ? "todo" : "waiting"}`}>
            <ul className="space-y-2 text-sm">{items.map((i) => <li key={i} className="flex gap-2"><Pill ok={ok === true}>{ok === true ? "✓" : ok === false ? "—" : "…"}</Pill>{i}</li>)}</ul>
          </Section>
        ))}
      </div>
    </div>
  );
}
