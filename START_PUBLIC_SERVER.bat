@echo off
chcp 65001 > nul
title OmniEnglish AI — Public HTTPS & LAN Server
cd /d E:\OmniEnglish_AI

echo ============================================================
echo   OMNIENGLISH AI — KHOI CHAY TRUY CAP DA THIET BI
echo ============================================================
echo.
echo [1/2] Dang bat FastAPI Backend tai 0.0.0.0:8088 ...
start "OmniEnglish-API-8088" cmd /k "E:\OmniEnglish_AI\.venv\Scripts\python.exe -m uvicorn backend.server:app --app-dir E:\OmniEnglish_AI --host 0.0.0.0 --port 8088 --proxy-headers --forwarded-allow-ips=*"

timeout /t 3 /nobreak > nul

echo [2/2] Dang mo Cloudflare Public HTTPS Tunnel (ho tro 4G/5G + Micro)...
echo Hay copy link https://xxxx.trycloudflare.com ben duoi de mo tren dien thoai!
echo.
E:\OmniEnglish_AI\tools\cloudflared.exe tunnel --url http://127.0.0.1:8088 --protocol http2 --no-autoupdate
