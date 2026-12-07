import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { PageHeader, Section } from "../components/kit";
import { Button } from "../components/ui/button";
import { Textarea } from "../components/ui/textarea";
import { Sparkles } from "lucide-react";

const EXAMPLES = [
  "ABD pazarı için 1 adet Sevgililer Günü kupası oluştur. Mevcut kupa şablonumu kullan. Minimum 2,50 dolar net kâr bırak. Ürünü Printify taslağı olarak hazırla.",
  "ABD pazarı için 5 adet pickleball oyuncularına hediye kupa oluştur, esprili ve özgün olsun. Printify taslağı hazırla.",
  "ABD pazarı için 50 adet Sevgililer Günü kupası oluştur. Mevcut kupa şablonumu kullan. Etsy rakiplerini araştır. Minimum 2,50 dolar net kâr bırak. Özgün tasarımlar, İngilizce SEO başlıkları, açıklamalar, 13 etiket ve iki özel ürün görseli oluştur. Kalan görselleri Printify mockup'larından al. Ürünleri Printify taslağı olarak hazırla. Yayın maliyetini bana bildir.",
];

const FLOW = ["CEO komutu analiz eder", "Pazar + rakip araştırması", "Kreatif konseptler", "Baskı dosyası (gerçek ölçü)", "SEO: başlık, açıklama, 13 etiket", "Kalite / telif kontrolü", "Decimal kâr kontrolü", "Printify yükleme + taslak", "Gerçek mockup + 2 özel görsel", "Toplu yayın onayı (sen)"];

export default function Command() {
  const [cmd, setCmd] = useState("");
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();
  const run = async () => {
    setBusy(true);
    try {
      const r = await api.post("/jobs", { command: cmd });
      toast.success(`Görev #${r.data.id} kuyruğa alındı`);
      nav(`/gorevler/${r.data.id}`);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-8">
      <PageHeader title="AI Komut Merkezi" sub="Türkçe yaz. Önce tek ürünle uçtan uca dene, sonra 5, sonra 50. Hiçbir ücretli yayın onayın olmadan yapılmaz." />
      <Section testId="command-panel">
        <Textarea data-testid="command-input" rows={6} value={cmd} onChange={(e) => setCmd(e.target.value)}
          placeholder="Örn: ABD pazarı için 5 adet Sevgililer Günü kupası oluştur…" className="resize-none font-mono text-sm" />
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            {EXAMPLES.map((e, i) => (
              <button key={i} data-testid={`command-example-${i}`} onClick={() => setCmd(e)} className="rounded-full border px-3 py-1 text-xs text-muted-foreground transition-colors hover:border-primary hover:text-foreground">
                {["1 ürün testi", "5 ürün testi", "50 ürün üretimi"][i]}
              </button>
            ))}
          </div>
          <Button data-testid="command-submit-button" onClick={run} disabled={busy || cmd.trim().length < 5}>
            <Sparkles size={16} className="mr-2" />{busy ? "Gönderiliyor…" : "Görevi başlat"}
          </Button>
        </div>
      </Section>
      <Section title="Komut işlendiğinde">
        <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {FLOW.map((f, i) => (
            <li key={f} className="rounded-md border p-3 text-sm" style={{ animationDelay: `${i * 40}ms` }}>
              <div className="font-mono text-xs text-primary">{String(i + 1).padStart(2, "0")}</div>{f}
            </li>
          ))}
        </ol>
        <p className="mt-4 text-xs text-muted-foreground">Gereksinimler: Printify token + seçili mağaza, varsayılan ürün şablonu (Şablonlar) ve bir AI sağlayıcısı (Gemini ücretsiz anahtar veya yerel Ollama). Eksikse görev açık bir hata mesajıyla duraklar.</p>
      </Section>
    </div>
  );
}
