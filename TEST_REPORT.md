# TEST_REPORT.md — 7 Aralık 2026

## Otomatik testler
| Test | Sonuç |
|---|---|
| `tests/test_pipeline.py` (8 test) — 2 ürünün baştan onaya kadar geçmesi, tekrar denemede mükerrer ürün oluşmaması, marka/telif engeli, AI kota hatasında görevin duraklaması, düşük çözünürlüğün reddi, min. 2,50 USD kâr / indirim / Offsite Ads, AI sağlayıcısı yokken hata, anahtarların şifreli saklanması | 8/8 geçti |
| Backend API regresyonu (testing agent, 30 test + 4 hesap testi) | 34/34 geçti |
| Frontend: giriş, hatalı parola mesajı, hesap bilgisi değiştirme, 12 sayfanın açılması, tema değiştirme, kâr hesaplayıcı, komut → görev | %100 |

**Not:** Pipeline testinde Printify ve Gemini, test içinde sahte yanıtlarla değiştirildi. Bu yüzden canlı API çağrıları doğrulanmadı.

## Canlı entegrasyonlar — DOĞRULANMADI (API anahtarı girilmedi)
- Geçerli Printify token, gerçek mağaza ve ürün senkronu, şablon içe aktarma, taslak yükleme, gerçek mockup alma
- Gemini metin üretimi ve gerçek kota davranışı
- Etsy OAuth ve sipariş senkronu
- Printify üzerinden Etsy yayını

## Doğrulanan hata durumları
- Printify token girilmemişse açık Türkçe hata veriliyor.
- AI sağlayıcısı yoksa görev duraklıyor ve Türkçe bir mesaj gösteriyor.
- Kullanıcı onayı olmadan yayın yapılmıyor: `confirm_cost` zorunlu, kanal `etsy` olmalı.

## Çözülen hatalar
- Giriş: test hesabı nedeniyle "hatalı" hatası alınıyordu. Hesap ve parola değiştirme ekranı ile `reset_admin.py` eklendi.
- Aynı CSV iki kez yüklenince metrikler ikiye katlanıyordu. Artık aynı satır tekrar eklenmiyor.
