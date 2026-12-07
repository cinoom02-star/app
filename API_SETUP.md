# API_SETUP.md — Anahtarların alınması
Tüm anahtarlar uygulamanın **Bağlantılar & Bütçe** ekranından girilir, sunucuda Fernet ile şifreli saklanır, tarayıcıya geri gönderilmez.

## Printify (zorunlu)
1. https://printify.com/app/account/api → "Generate token".
2. Kapsamlar: `shops.read`, `catalog.read`, `print_providers.read`, `products.read`, `products.write`, `uploads.read`, `uploads.write`, `orders.read`.
3. Panelde yapıştır → "Gerçek API çağrısıyla doğrula" → mağazanı seç (kanal `etsy` olmalı).
Token 1 yıl geçerlidir. 401 = geçersiz/süresi dolmuş, 403 = kapsam eksik.

## Gemini (ücretsiz metin üretimi)
1. https://aistudio.google.com/apikey → API anahtarı oluştur. Faturalandırma **açmayın** (ücretsiz katman).
2. Panelde gir → "Güncel modelleri API'den getir" → bir *flash* modeli seç → "Test çağrısı".
Kota dolunca görev duraklar, `retryDelay` sonra otomatik devam eder; Ollama açıksa ona geçer. Ücretli modele izinsiz geçilmez.

## Ollama (opsiyonel, yerel, ücretsiz)
https://ollama.com → kur → `ollama pull llama3.1:8b` (veya qwen2.5:7b) → panelde URL `http://localhost:11434` + model adı → aktif et.

## Etsy (opsiyonel — sipariş/ilan senkronu)
1. https://www.etsy.com/developers/your-apps → uygulama oluştur (kişisel kullanım). Onay gerekebilir.
2. Callback URL: `http://localhost:8001/api/etsy/callback` (Windows) veya sunucu adresin + `/api/etsy/callback`.
3. Keystring + Shared Secret'ı panelde gir → "OAuth ile bağlan" → "Bağlantıyı test et".
Yayın Etsy API ile değil **Printify'ın Etsy entegrasyonu** ile yapılır (mükerrer ilan önlenir).

## OpenAI (opsiyonel, ücretli, varsayılan kapalı)
Anahtar + "Ücretli AI bütçesi" > 0 olmadan hiçbir çağrı yapılmaz. Gerçekleşen maliyet token × girdiğiniz fiyattan hesaplanır.

## Henüz desteklenmeyen
Pinterest API, Meta (Instagram/Facebook), TikTok, ComfyUI, Gemini görsel üretimi — bkz. Yol Haritası.
