# KZLY POD AI — PRD
## Problem
Kişisel, Türkçe, çok ajanlı POD işletim sistemi: KzlyStore (Etsy + Printify, satıcı ülke TR, hedef pazar ABD, minimum net kâr 2,50 USD, hedef tarih 14.02.2027). Sahte veri yok. Ücretli işlemler varsayılan olarak kapalı. Windows'ta ve Emergent olmadan bağımsız çalışabilmeli.

## Mimari
FastAPI + SQLAlchemy + SQLite (Alembic), kalıcı veritabanı kuyruğu ve worker thread, Pillow tasarım motoru, AI adaptörü (Gemini, Ollama, OpenAI kapalı), React + shadcn arayüz. Arayüz CRA ile yapıldı, Vite/TypeScript değil.

## Yapılanlar (7 Aralık 2026)
- Yönetici girişi (bcrypt + JWT), hesap bilgisi değiştirme, reset_admin.py, Fernet ile şifrelenmiş anahtarlar
- Printify: token doğrulama, mağaza seçimi, ürün senkronu, katalog/varyant/kargo önbelleği, şablon içe aktarma, yükleme ve ürün oluşturma, mockup, yayın, sipariş senkronu
- Decimal kâr motoru ve Türkiye Etsy ücret tablosu (kaynak ve tarih ile), kur çekme
- 12 ajan, CEO → araştırma → konsept → tasarım → SEO → kalite → fiyat → yükleme → mockup → onay
- Kapak, lifestyle, Pinterest, kare ve hikâye görselleri; Pinterest için manuel paylaşım paketi ve takvim
- Dashboard (kaynak ve tarih ile, veri yoksa "Veri mevcut değil"), iş planı, sabah raporu, CSV içe aktarma, performans ajanı
- Etsy OAuth (PKCE), dokümanlar, Windows bat dosyaları

## Bekleyen işler
- P0: Kullanıcı Printify token'ı ve Gemini anahtarı girince 1 ürünlük canlı uçtan uca test
- P1: Pinterest API, FFmpeg video arayüzü, manuel tasarım yükleme, özel görsellerin Etsy'ye API ile eklenmesi
- P2: ComfyUI ve Gemini görsel üretimi, reklam API'leri, alternatif POD sağlayıcıları ve pazaryerleri, PostgreSQL testi
