import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg, dt } from "../lib/api";
import { PageHeader, Section, Pill } from "../components/kit";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Switch } from "../components/ui/switch";

const SecretField = ({ k, label, secrets, reload, help }) => {
  const [v, setV] = useState("");
  const save = (val) => api.put("/settings/secret", { key: k, value: val }).then(() => { toast.success(val ? "Şifreli kaydedildi" : "Silindi"); setV(""); reload(); }).catch((e) => toast.error(errMsg(e)));
  const s = secrets[k] || {};
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs"><span className="font-semibold">{label}</span><Pill ok={s.set}>{s.set ? `kayıtlı · ${dt(s.updated_at)}` : "girilmedi"}</Pill></div>
      <div className="flex gap-2">
        <Input data-testid={`secret-${k}`} type="password" autoComplete="off" value={v} onChange={(e) => setV(e.target.value)} placeholder={s.set ? "•••••••• (değiştirmek için yeni değer)" : "Değeri yapıştırın"} />
        <Button size="sm" onClick={() => save(v)} disabled={!v} data-testid={`secret-save-${k}`}>Kaydet</Button>
        {s.set && <Button size="sm" variant="ghost" onClick={() => save(null)}>Sil</Button>}
      </div>
      {help && <p className="text-[11px] text-muted-foreground">{help}</p>}
    </div>
  );
};

const Setting = ({ k, label, vals, onSave, mono = true }) => {
  const [v, setV] = useState(vals[k] || "");
  useEffect(() => setV(vals[k] || ""), [vals, k]);
  return (
    <label className="text-xs text-muted-foreground">{label}
      <div className="mt-1 flex gap-2"><Input data-testid={`setting-${k}`} className={mono ? "font-mono" : ""} value={v} onChange={(e) => setV(e.target.value)} />
        <Button size="sm" variant="outline" onClick={() => onSave({ [k]: v })}>Kaydet</Button></div>
    </label>
  );
};

const Toggle = ({ k, label, vals, onSave }) => (
  <label className="flex items-center justify-between gap-2 text-sm">{label}
    <Switch data-testid={`toggle-${k}`} checked={vals[k] === "true"} onCheckedChange={(c) => onSave({ [k]: c ? "true" : "false" })} /></label>
);

const Account = () => {
  const [f, setF] = useState({ current_password: "", email: "", new_password: "" });
  useEffect(() => { api.get("/auth/me").then((r) => setF((x) => ({ ...x, email: r.data.email }))); }, []);
  const save = () => api.put("/auth/credentials", f).then(() => { toast.success("Giriş bilgileri güncellendi"); setF({ ...f, current_password: "", new_password: "" }); }).catch((e) => toast.error(errMsg(e)));
  return (
    <Section title="Yönetici hesabı" testId="account-section">
      <div className="grid gap-3 md:grid-cols-4">
        <Input data-testid="account-email-input" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} placeholder="E-posta" />
        <Input data-testid="account-current-password" type="password" value={f.current_password} onChange={(e) => setF({ ...f, current_password: e.target.value })} placeholder="Mevcut parola" />
        <Input data-testid="account-new-password" type="password" value={f.new_password} onChange={(e) => setF({ ...f, new_password: e.target.value })} placeholder="Yeni parola (min 8)" />
        <Button data-testid="account-save-btn" onClick={save} disabled={!f.current_password || f.new_password.length < 8}>Güncelle</Button>
      </div>
      <p className="mt-2 text-[11px] text-muted-foreground">Parolayı unutursan sunucuda: <code>python reset_admin.py eposta parola</code></p>
    </Section>
  );
};

export default function Connections() {
  const [data, setData] = useState(null);
  const [models, setModels] = useState(null);
  const [usage, setUsage] = useState(null);
  const [hw, setHw] = useState(null);
  const load = () => {
    api.get("/settings").then((r) => setData(r.data));
    api.get("/ai/usage").then((r) => setUsage(r.data));
  };
  useEffect(() => { load(); api.get("/system/hardware").then((r) => setHw(r.data)); }, []);
  const save = (values) => api.put("/settings", { values }).then(() => { toast.success("Kaydedildi"); load(); }).catch((e) => toast.error(errMsg(e)));
  const listModels = () => api.get("/ai/models").then((r) => setModels(r.data.models)).catch((e) => toast.error(errMsg(e)));
  const test = () => api.post("/ai/test").then(() => toast.success("AI bağlantısı çalışıyor")).catch((e) => toast.error(errMsg(e)));
  const verifyPf = () => api.post("/printify/verify").then((r) => { toast.success(`Doğrulandı · ${r.data.shops.length} mağaza`); load(); }).catch((e) => { toast.error(errMsg(e)); load(); });
  const etsyConnect = () => api.post("/etsy/connect-url", { origin: window.location.origin }).then((r) => window.open(r.data.url, "_blank")).catch((e) => toast.error(errMsg(e)));
  const etsyTest = () => api.post("/etsy/test").then(() => { toast.success("Etsy bağlı"); load(); }).catch((e) => toast.error(errMsg(e)));
  if (!data) return <div className="text-muted-foreground">Yükleniyor…</div>;
  const v = data.values;
  return (
    <div className="space-y-6">
      <PageHeader title="Bağlantılar & Bütçe" sub="Tüm anahtarlar sunucuda şifreli (Fernet) saklanır, tarayıcıya ve loglara asla gönderilmez. Ücretli servisler varsayılan olarak kapalıdır." />
      <Account />
      <div className="grid gap-6 lg:grid-cols-2">
        <Section title="Printify" testId="conn-printify" right={<Pill ok={!!v.printify_verified_at}>{v.printify_verified_at ? "doğrulandı" : "bağlı değil"}</Pill>}>
          <div className="space-y-3">
            <SecretField k="printify_token" label="Personal Access Token" secrets={data.secrets} reload={load} help="Printify > My Profile > Connections. Kapsamlar: shops.read, catalog.read, products.read/write, uploads.write, orders.read. Token 1 yıl geçerlidir." />
            <Button size="sm" onClick={verifyPf} data-testid="conn-printify-verify">Gerçek API çağrısıyla doğrula</Button>
            {v.printify_last_error && <div className="text-xs text-destructive">{v.printify_last_error}</div>}
          </div>
        </Section>
        <Section title="Etsy (Seller App · OAuth)" testId="conn-etsy" right={<Pill ok={!!v.etsy_verified_at}>{v.etsy_verified_at ? "bağlı" : "bağlı değil"}</Pill>}>
          <div className="space-y-3">
            <SecretField k="etsy_keystring" label="API Keystring" secrets={data.secrets} reload={load} />
            <SecretField k="etsy_shared_secret" label="Shared Secret" secrets={data.secrets} reload={load} help="Şubat 2026'dan beri x-api-key = keystring:shared_secret zorunlu." />
            <p className="text-[11px] text-muted-foreground">Etsy Developers'da redirect URI olarak kaydedin: <code>{window.location.origin}/api/etsy/callback</code>. Etsy uygulama onayı gerekir; onaysız bağlantı çalışmaz. Yayın Printify üzerinden yapılır.</p>
            <div className="flex gap-2"><Button size="sm" onClick={etsyConnect} data-testid="conn-etsy-connect">OAuth ile bağlan</Button><Button size="sm" variant="outline" onClick={etsyTest} data-testid="conn-etsy-test">Bağlantıyı test et</Button></div>
            {v.etsy_last_error && <div className="text-xs text-destructive">{v.etsy_last_error}</div>}
          </div>
        </Section>
        <Section title="AI Motoru" testId="conn-ai">
          <div className="space-y-4">
            <label className="flex items-center justify-between text-sm">Birincil sağlayıcı
              <select data-testid="ai-primary-select" value={v.ai_primary || "gemini"} onChange={(e) => save({ ai_primary: e.target.value })} className="rounded border bg-background p-1 text-sm">
                <option value="gemini">Gemini (ücretsiz kota)</option><option value="ollama">Ollama (yerel)</option>
              </select></label>
            <Toggle k="gemini_enabled" label="Gemini aktif" vals={v} onSave={save} />
            <SecretField k="gemini_api_key" label="Gemini API anahtarı" secrets={data.secrets} reload={load} help="aistudio.google.com/apikey — ücretsiz katman. Faturalandırma açarsanız çağrılar ücretlenebilir." />
            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm" variant="outline" onClick={listModels} data-testid="ai-list-models">Güncel modelleri API'den getir</Button>
              <Button size="sm" variant="outline" onClick={test} data-testid="ai-test-btn">Test çağrısı</Button>
              <span className="font-mono text-xs">Seçili: {v.gemini_model || "—"}</span>
            </div>
            {models && (
              <select data-testid="ai-model-select" value={v.gemini_model || ""} onChange={(e) => save({ gemini_model: e.target.value })} className="w-full rounded border bg-background p-2 font-mono text-xs">
                <option value="">— model seçin —</option>
                {models.map((m) => <option key={m.name} value={m.name}>{m.name} · {m.display}</option>)}
              </select>
            )}
            {v.gemini_last_error && <div className="text-xs text-destructive">Son hata: {v.gemini_last_error}</div>}
            <div className="border-t pt-3"><Toggle k="ollama_enabled" label="Ollama (yerel, ücretsiz) — kota dolunca yedek" vals={v} onSave={save} /></div>
            <div className="grid grid-cols-2 gap-2"><Setting k="ollama_url" label="Ollama URL" vals={v} onSave={save} /><Setting k="ollama_model" label="Ollama model" vals={v} onSave={save} /></div>
            <div className="border-t pt-3"><Toggle k="openai_enabled" label="OpenAI (ücretli — bütçe > 0 olmadan çağrılmaz)" vals={v} onSave={save} /></div>
            <SecretField k="openai_api_key" label="OpenAI API anahtarı (opsiyonel)" secrets={data.secrets} reload={load} />
            <Setting k="ai_min_interval_sec" label="AI çağrıları arası min. bekleme (sn, ücretsiz kota için)" vals={v} onSave={save} />
          </div>
        </Section>
        <Section title="Bütçe & kota" testId="conn-budget">
          <div className="space-y-3">
            <Setting k="paid_ai_budget_usd" label="Ücretli AI bütçesi (USD) — varsayılan 0" vals={v} onSave={save} />
            <div className="font-mono text-xs">Harcanan (gerçekleşen, OpenAI): ${v.paid_ai_spent_usd || "0"}</div>
            <Setting k="ads_budget_usd" label="Reklam bütçesi (USD) — varsayılan 0, otomatik harcama yok" vals={v} onSave={save} />
            <Setting k="ads_spent_usd" label="Gerçekleşen reklam gideri (manuel, USD)" vals={v} onSave={save} />
            <Setting k="min_net_profit_usd" label="Minimum net kâr (USD)" vals={v} onSave={save} />
            <label className="flex items-center justify-between text-sm">Kargo stratejisi
              <select data-testid="shipping-strategy-select" value={v.shipping_strategy} onChange={(e) => save({ shipping_strategy: e.target.value })} className="rounded border bg-background p-1 text-sm">
                <option value="pass_through">Müşteri kargo öder (Printify maliyeti)</option><option value="free_shipping">Ücretsiz kargo (fiyata dahil)</option>
              </select></label>
            <Setting k="risk_reserve_pct" label="İade/hasar risk karşılığı (%)" vals={v} onSave={save} />
            <Setting k="pinterest_pins_per_day" label="Günlük Pin hedefi" vals={v} onSave={save} />
            {usage && (
              <div className="rounded border p-2 text-xs">
                <div className="font-semibold">AI kullanımı</div>
                {usage.usage.length === 0 ? <div className="text-muted-foreground">Henüz çağrı yok.</div> : usage.usage.map((u) => (
                  <div key={u.provider + u.model} className="font-mono">{u.provider}/{u.model}: {u.calls} çağrı · {u.tokens_in + u.tokens_out} token · {u.cost_usd}</div>
                ))}
                {usage.last_errors.map((e, i) => <div key={i} className="text-destructive">{e.provider}: {e.error}</div>)}
                <div className="mt-1 text-muted-foreground">{usage.note}</div>
              </div>
            )}
          </div>
        </Section>
        <Section title="Donanım & yerel görsel üretimi" testId="conn-hardware">
          {hw && (
            <div className="space-y-1 text-xs">
              <div className="font-mono">{hw.os} · {hw.cpu_count} CPU · {hw.ram_gb ?? "?"} GB RAM · GPU: {hw.gpu || "yok"} · FFmpeg: {hw.ffmpeg ? "var" : "yok"}</div>
              <div className={hw.local_image_gen_ok ? "text-[hsl(var(--ok))]" : "text-[hsl(var(--warn))]"}>{hw.verdict}</div>
              <div className="text-muted-foreground">ComfyUI ve Gemini görsel üretim entegrasyonları henüz geliştirilmedi (Yol Haritası).</div>
            </div>
          )}
        </Section>
        <Section title="Pinterest · Instagram · Facebook · TikTok" testId="conn-social">
          <p className="text-xs text-muted-foreground">Bağlı değil. Resmi OAuth entegrasyonları henüz geliştirilmedi; şu an manuel paylaşım paketleri hazırlanıyor (Pinterest & Sosyal ekranı).</p>
        </Section>
      </div>
    </div>
  );
}
