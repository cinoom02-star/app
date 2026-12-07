# RESEARCH.md — Rakip sistemler, platform kuralları ve uygulanabilirlik
Araştırma tarihi: **7 Aralık 2026**. Fiyatlar üçüncü taraf karşılaştırma sitelerinden derlenmiştir; satın almadan önce satıcı sitesinden doğrulayın.

## 1. Rakip / referans sistemler
| Sistem | Ne yapar | Fiyat (yaklaşık) | Bizim aldığımız fikir |
|---|---|---|---|
| eRank | Anahtar kelime araştırma, ilan denetimi, trend | Ücretsiz katman; $5.99 / $9.99 / $29.99 aylık | İlan denetimi → QC ajanı (başlık/etiket/tekrar kontrolü) |
| Marmalead | Anahtar kelime, sezonsallık | $19/ay, $190/yıl, $300 ömür boyu | Sezon odaklı araştırma ajanı |
| EverBee | Ürün satış tahmini, araştırma | Ücretsiz Hobby; ~$29/ay | Tahminleri "tahmin" etiketiyle gösterme |
| EHunt (EtsyHunt) | 100M+ ilan veritabanı | $9.99–$79.99/ay | Kendi veritabanı yok → kullanıcının CSV dışa aktarımını içe alıyoruz |
| Alura | Araştırma, ilan optimizasyonu, kâr takibi | Ücretsiz; $11.99 / $29.99 / $69.99 | Kâr takibi + dashboard |
| MyDesigns | POD otomasyonu, mockup, çoklu kanal yayın | $24.99 / $49.99 / $99.99 aylık | Toplu üretim kuyruğu + mockup + yayın onayı |
| Vela | Toplu ilan düzenleme, çoklu pazar | ~$29.95/ay/mağaza | Platform adaptör mimarisi (gelecek) |
| Printify | POD üretim ağı, REST API, mockup | Ücretsiz / Premium ~ $29/ay | Resmi API ile taslak ürün + gerçek mockup |
| Printful / Gelato | POD üretim, API | Ürün bazlı | Alternatif POD adaptörü (henüz yok) |
| Merch Informer | Amazon Merch araştırma, TM kontrolü | ~$10+/ay | Marka/telif kara listesi |
| Pinterest Business | Organik Pin, Analytics, Ads | Ücretsiz (Ads ücretli) | 1000×1500 Pin paketi + ABD saat dilimi takvimi |

Kaynaklar: https://searcheye.io/blog/best-etsy-seller-tools · https://tratha.com/en/comparing-ai-etsy-seller-tools/ · https://makebox.ai/etsy/compare · https://dazzlecommerce.com/guides/comparisons/etsy-seo-tools/ · https://minttags.com/blog/best-etsy-seo-tools-2026

Rakiplerin kodu, veritabanı, tasarımı veya ücretli servisi kopyalanmamıştır; yalnızca kamuya açık özellik açıklamaları incelenmiştir.

## 2. Doğrulanan platform bilgileri
### Printify API (https://developers.printify.com/ — 7.12.2026)
- Kişisel erişim tokenı (1 yıl geçerli), `Authorization: Bearer`, `User-Agent` zorunlu, CORS yok → yalnızca backend.
- Limitler: 600 istek/dk genel, katalog 100 istek/dk, yayınlama 200 istek/30 dk, hata oranı < %5.
- Kullanılan uç noktalar: `GET /v1/shops.json`, `GET /v1/shops/{id}/products.json` (limit ≤ 50), `GET /v1/shops/{id}/products/{pid}.json`,
  `GET /v1/catalog/blueprints.json`, `.../blueprints/{id}/print_providers.json`, `.../variants.json` (placeholder width/height px),
  `.../shipping.json` (ABD first/additional cent), `POST /v1/uploads/images.json`, `POST /v1/shops/{id}/products.json`,
  `POST /v1/shops/{id}/products/{pid}/publish.json`, `GET /v1/shops/{id}/orders.json`.
- Katalog API üretim maliyeti döndürmez; maliyet mevcut ürünün varyant `cost` alanından alınır.

### Etsy (Türkiye satıcısı) — https://www.etsy.com/legal/fees/
- İlan ücreti 0,20 USD (satışta otomatik yenileme). İşlem ücreti %6,5 (ürün + kargo + hediye paketi).
- Etsy Payments (TR): %6,5 + 14 TRY / sipariş. Düzenleyici işletim ücreti (TR): %1,67 (Haziran 2026 güncellemesi).
- Ücretlere %20 KDV (VAT ID yoksa). Para birimi dönüşümü %2,5. Offsite Ads %15 (yıllık < 10.000 USD) / %12.
- Para çekme: 600 TRY altı ödemelerde 42 TRY. Kaynaklar: https://help.etsy.com/hc/en-us/articles/115015628847 · https://help.etsy.com/hc/en-us/articles/1500011073202
- Etsy Open API v3: Şubat 2026'dan itibaren `x-api-key: keystring:shared_secret` zorunlu (https://github.com/etsy/open-api/discussions/1521). OAuth 2.0 PKCE.
- Etsy Stats (ziyaret/gösterim) API'de yok → CSV/manuel. Scraping Etsy şartlarına aykırı → yapılmaz.

### Gemini API — https://ai.google.dev/
- `GET v1beta/models` ile güncel modeller çalışma anında listelenir; model adı sabitlenmez.
- 429 = kota/hız limiti; `retryDelay` alanına uyulur. Ücretsiz katman limitleri projeye göre değişir.

## 3. Ücretsiz uygulanabilir / ücretli veri gerektiren
| Özellik | Durum |
|---|---|
| Printify katalog, maliyet, kargo, taslak, mockup | Ücretsiz (Printify hesabı) |
| Etsy ücret/kâr hesabı | Ücretsiz |
| Tipografi tasarım motoru, kapak/lifestyle kompozisyonu | Ücretsiz (yerel) |
| SEO/konsept metni | Gemini ücretsiz kota veya Ollama (ücretsiz) |
| Kur verisi | Ücretsiz (open.er-api.com) |
| Gerçek arama hacmi, rakip satış tahmini | **Ücretli veri** (eRank/EverBee/EHunt) → CSV içe aktarma ile desteklenir |
| Google/Pinterest Trends | Resmi ücretsiz API yok/kısıtlı → manuel |
| Etsy/Pinterest/Meta reklamları | Ücretli, varsayılan kapalı |
| AI görsel üretimi (Gemini/OpenAI) | Ücretli olabilir; ComfyUI yerel için GPU gerekir |
