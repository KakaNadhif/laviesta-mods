@echo off
title Mabar Fabric Pack - Server & Cloudflare Tunnel
cd /d "%~dp0"

echo [1/2] Menjalankan server Modpack di http://localhost:8124 ...
start "Modpack Server (Port 8124)" cmd /k "set ADMIN_PIN=1234 && python -u server.py"

timeout /t 2 /nobreak > nul

echo [2/2] Membuka Cloudflare Tunnel publik...
echo Salin link https://....trycloudflare.com yang muncul di bawah dan kirim ke temanmu!
echo.
cloudflared.exe tunnel --url http://localhost:8124
pause
