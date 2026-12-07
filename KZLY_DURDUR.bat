@echo off
chcp 65001 >nul
taskkill /FI "WINDOWTITLE eq KZLY-SUNUCU*" /T /F >nul 2>nul
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8001" ^| findstr "LISTENING"') do taskkill /PID %%p /F >nul 2>nul
echo KZLY POD AI durduruldu. Gorevler veritabaninda saklanir; yeniden baslatinca kaldigi yerden devam eder.
timeout /t 3 >nul
