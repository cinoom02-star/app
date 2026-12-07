# WINDOWS_INSTALL.md
## Gereksinimler
- Windows 10/11, Python 3.12 (kurulumda **Add python.exe to PATH**), Node.js 20 LTS, Git (opsiyonel).
- FFmpeg (opsiyonel, video için): https://www.gyan.dev/ffmpeg/builds/ → `bin` klasörünü PATH'e ekleyin.

## Kurulum
1. Projeyi GitHub'dan indirin (Code → Download ZIP) ve örn. `C:\KZLY` içine açın.
2. `KZLY_KURULUM.bat` dosyasına çift tıklayın. Sanal ortam, bağımlılıklar, `backend\.env` (rastgele gizli anahtar) ve arayüz derlemesi otomatik yapılır.
3. `KZLY_BASLAT.bat` → tarayıcıda http://localhost:8001 açılır → yönetici hesabını oluşturun.
4. Durdurmak için `KZLY_DURDUR.bat`. Görevler SQLite'ta (`backend\data\kzly.db`) saklanır; yeniden başlatınca devam eder.

## Veriler
- Veritabanı: `backend\data\kzly.db` · Ürün dosyaları: `backend\data\products\jobX_itemNNN\` · Yedekler: `backend\data\backups\`
- Yedek: panel → Sistem Logları → "Veritabanı yedeği al".

## Sorun giderme
- Log: `backend\data\server.log`.
- Port dolu: `KZLY_DURDUR.bat` çalıştırın.
- `APP_SECRET_KEY` değişirse kayıtlı API anahtarları çözülemez; yeniden girmeniz gerekir.
