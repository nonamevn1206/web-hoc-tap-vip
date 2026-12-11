@echo off
setlocal
cd /d E:\Zopalish_ULTRA

echo =====================================================
echo  ZOPALISH 24/7 HOST (LOCAL UVICORN + CLOUDFLARE TUNNEL)
echo  Khong can mo port modem - HTTPS tu dong cho zopalish.id.vn
echo =====================================================

where cloudflared >nul 2>nul
if errorlevel 1 (
  echo [!] Chua thay cloudflared. Cai bang PowerShell:
  echo     winget install Cloudflare.cloudflared
  echo [!] Van khoi dong server cuc bo tai http://127.0.0.1:8080 ...
  start "Zopalish API 8080" cmd /k "E:\Zopalish_ULTRA\.venv\Scripts\python.exe -m uvicorn backend.server:app --host 127.0.0.1 --port 8080"
  goto :eof
)

start "Zopalish API 8080" cmd /k "E:\Zopalish_ULTRA\.venv\Scripts\python.exe -m uvicorn backend.server:app --host 127.0.0.1 --port 8080"
timeout /t 3 /nobreak >nul
if defined CLOUDFLARE_TUNNEL_TOKEN (
  echo [+] Dang chay Named Cloudflare Tunnel 24/7...
  cloudflared tunnel run --token "%CLOUDFLARE_TUNNEL_TOKEN%"
) else (
  echo [+] Chua set CLOUDFLARE_TUNNEL_TOKEN -> mo Quick Tunnel tam HTTPS:
  cloudflared tunnel --url http://127.0.0.1:8080
)
