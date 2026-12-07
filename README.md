# KZLY POD AI — Otonom POD E-Ticaret İşletim Sistemi

KzlyStore (Etsy × Printify, satıcı ülke: Türkiye, hedef pazar: ABD) için kişisel, çok ajanlı yönetim sistemi.
Tek bir Türkçe komutla: araştırma → konsept → gerçek ölçüde baskı dosyası → Etsy SEO → kalite/telif kontrolü →
Decimal kâr kontrolü → Printify taslak ürün → gerçek mockup + 2 özel görsel → **senin onayınla** Etsy yayını.

> Satış garantisi yoktur. Sahte veri, sahte istatistik, sahte trafik yoktur. Veri yoksa "Veri mevcut değil" yazar.

## Mimari
| Katman | Teknoloji |
|---|---|
| Backend | Python 3.11/3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic |
| Veritabanı | SQLite (varsayılan, WAL). `DATABASE_URL` ile PostgreSQL'e geçilebilir (test edilmedi) |
| Görev kuyruğu | DB tabanlı kalıcı kuyruk + arka plan worker thread (`worker.py`), Redis gerekmez |
| Görsel | Pillow programatik tipografi motoru, SIL OFL fontlar (`backend/fonts`), FFmpeg opsiyonel |
| AI | Sağlayıcı adaptörü (`ai.py`): Gemini (kendi anahtarın), Ollama (yerel), OpenAI (varsayılan kapalı, bütçe 0) |
| Frontend | React 19 (CRA/craco), Tailwind, shadcn/ui, Türkçe, koyu/açık tema |

Not: Spesifikasyonda Vite + TypeScript önerildi; mevcut çalışma ortamı CRA + JavaScript olduğu için arayüz bu yapıdadır.
Emergent'e özel hiçbir servis, kredi veya AI gateway kullanılmaz; kod GitHub'a aktarılıp Windows'ta bağımsız çalışır.

## Modüller (backend)
- `printify.py` — resmi Printify REST v1 istemcisi (retry, 429 Retry-After)
- `agents.py` — 12 ajan + ürün durum makinesi (her ürün ayrı kayıt, idempotency anahtarı)
- `pricing.py` — Decimal kâr motoru (Türkiye Etsy ücretleri + KDV, Offsite Ads, indirim, kur, risk)
- `design.py` — baskı dosyası üretimi/doğrulaması, kapak, lifestyle, Pinterest/kare/hikâye görselleri
- `etsy.py` — Etsy Open API v3 OAuth (PKCE) + `keystring:shared_secret` başlığı
- `reports.py` — dashboard metrikleri (kaynak + tarih), iş planı, her sabah 06:00 (İstanbul) Türkçe rapor
- `routes_core.py`, `routes_shop.py` — `/api` uç noktaları

## Hızlı başlangıç
Windows: `WINDOWS_INSTALL.md` → `KZLY_KURULUM.bat`, `KZLY_BASLAT.bat`, `KZLY_DURDUR.bat`.
API anahtarları: `API_SETUP.md`. Sunucu: `DEPLOYMENT.md`. Araştırma: `RESEARCH.md`. Testler: `TEST_REPORT.md`.

## İlk kullanım sırası
1. İlk açılışta yönetici hesabını oluştur.
2. Bağlantılar → Printify token → "Gerçek API çağrısıyla doğrula" → mağaza seç.
3. Printify & Katalog → "Ürünleri senkronize et" → kupanda "Şablon yap" (Ana Kupa Şablonu).
4. Kâr Merkezi → "Güncel kuru çek" ve ücret tablosunu resmi Etsy sayfasından doğrula.
5. Bağlantılar → Gemini anahtarı → "Güncel modelleri API'den getir" → model seç → test.
6. AI Komut Merkezi → "1 ürün testi" → Görev Kuyruğu'ndan izle → onayla. Sonra 5, sonra 50.
