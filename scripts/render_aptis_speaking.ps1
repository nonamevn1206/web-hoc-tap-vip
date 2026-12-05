$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$items = Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot 'aptis_speaking_prompts.json') | ConvertFrom-Json
$directory = Join-Path (Split-Path $PSScriptRoot) 'web_portal/assets/aptis-speaking'
New-Item -Force -ItemType Directory $directory | Out-Null
$speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $speech.SelectVoice('Microsoft Zira Desktop')
    foreach ($item in $items) {
        $bytes = [Text.Encoding]::UTF8.GetBytes($item[0])
        $hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($bytes)).Replace('-','').ToLowerInvariant()
        $path = Join-Path $directory "$hash.wav"
        if (Test-Path -LiteralPath $path) { continue }
        $temp = "$path.$PID.tmp"
        $speech.SetOutputToWaveFile($temp)
        $speech.Speak($item[0])
        $speech.SetOutputToNull()
        Move-Item -LiteralPath $temp -Destination $path
    }
} finally { $speech.Dispose() }
