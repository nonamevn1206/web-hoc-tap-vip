$ErrorActionPreference = 'Stop'
Set-Location 'E:\Zopalish_ULTRA'

if (Test-Path '.env') {
    Write-Error 'Refusing to start local preview while .env exists in E:\Zopalish_ULTRA.'
    exit 1
}

$port = 8089
$listening = netstat -ano | Select-String ":$port\s+.*LISTENING"
if ($listening) {
    Write-Host "Port $port already listening; stopping stale listener cleanly or reusing..."
    $listening | ForEach-Object {
        $cols = ($_ -split '\s+') | Where-Object { $_ }
        $pidVal = $cols[-1]
        if ($pidVal -match '^\d+$' -and [int]$pidVal -gt 0) {
            Stop-Process -Id ([int]$pidVal) -Force -ErrorAction SilentlyContinue
        }
    }
    Start-Sleep -Milliseconds 600
}

$env:ZOPALISH_BUILD_ID = 'LIQUID-GLASS-RELEASE-20261205-r1'
$env:OMNI_USER_DB_PATH = 'E:\Zopalish_ULTRA\.cache\v43_preview\users.db'
$env:MONETIZATION_ENABLED = 'false'
$env:OMNI_SKIP_PREWARM = '0'
$env:TURSO_DATABASE_URL = ''
$env:TURSO_AUTH_TOKEN = ''
$env:DATABASE_URL = ''
$env:GDRIVE_SERVICE_ACCOUNT_JSON = ''
$env:GROQ_API_KEY = ''

Write-Host 'Starting Zopalish V4.3 Isolated Preview at http://127.0.0.1:8089'
& 'E:\OmniEnglish_AI\.venv\Scripts\python.exe' -B -m uvicorn backend.server:app --host 127.0.0.1 --port $port
