$ErrorActionPreference = 'Stop'
Set-Location 'E:\Zopalish_ULTRA\frontend_next'

$port = 8090
$listening = netstat -ano | Select-String ":$port\s+.*LISTENING"
if ($listening) {
    Write-Host "Port $port already listening; stopping stale listener cleanly..."
    $listening | ForEach-Object {
        $cols = ($_ -split '\s+') | Where-Object { $_ }
        $pidVal = $cols[-1]
        if ($pidVal -match '^\d+$' -and [int]$pidVal -gt 0) {
            Stop-Process -Id ([int]$pidVal) -Force -ErrorAction SilentlyContinue
        }
    }
    Start-Sleep -Milliseconds 600
}

Write-Host 'Starting Zopalish Next (React + Vite) at http://127.0.0.1:8090'
npm run dev -- --host 127.0.0.1 --port 8090
