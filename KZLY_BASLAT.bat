@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (echo Once KZLY_KURULUM.bat calistirin. & pause & exit /b 1)
call .venv\Scripts\activate.bat
cd backend
start "KZLY-SUNUCU" /min cmd /c "python -m uvicorn server:app --host 127.0.0.1 --port 8001 > data\server.log 2>&1"
timeout /t 4 >nul
start "" http://localhost:8001
echo KZLY POD AI calisiyor: http://localhost:8001  (durdurmak icin KZLY_DURDUR.bat)
