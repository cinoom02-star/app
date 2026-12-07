@echo off
chcp 65001 >nul
title KZLY POD AI - Kurulum
cd /d "%~dp0"
echo === KZLY POD AI kurulumu ===
where python >nul 2>nul || (echo [HATA] Python 3.12 gerekli: https://www.python.org/downloads/  ^(kurarken "Add to PATH" isaretleyin^) & pause & exit /b 1)
where node >nul 2>nul || (echo [HATA] Node.js 20 LTS gerekli: https://nodejs.org & pause & exit /b 1)

echo [1/5] Python sanal ortami olusturuluyor...
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
echo [2/5] Backend bagimliliklari yukleniyor...
python -m pip install --upgrade pip >nul
pip install -r backend\requirements-core.txt || (echo [HATA] pip kurulumu basarisiz & pause & exit /b 1)

echo [3/5] Ortam dosyasi hazirlaniyor...
python -c "import secrets,pathlib;p=pathlib.Path('backend/.env');p.exists() or p.write_text('DATABASE_URL=sqlite:///./data/kzly.db\nDATA_DIR=./data\nAPP_SECRET_KEY='+secrets.token_hex(32)+'\nCORS_ORIGINS=http://localhost:8001\nFRONTEND_DIST=../frontend/build\n',encoding='utf-8')"
if not exist backend\data mkdir backend\data

echo [4/5] Frontend bagimliliklari yukleniyor...
call corepack enable >nul 2>nul
cd frontend
echo REACT_APP_BACKEND_URL=http://localhost:8001> .env.production.local
call yarn install || (echo [HATA] yarn install basarisiz & pause & exit /b 1)
echo [5/5] Arayuz derleniyor...
call yarn build || (echo [HATA] yarn build basarisiz & pause & exit /b 1)
cd ..
echo.
echo Kurulum tamamlandi. Baslatmak icin KZLY_BASLAT.bat dosyasini calistirin.
pause
