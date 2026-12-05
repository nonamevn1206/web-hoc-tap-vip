$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech

$pairs = @(
    @{ json = 'toeic_speaking_prompts.json'; dir = 'web_portal/assets/toeic-speaking' },
    @{ json = 'cambridge_speaking_prompts.json'; dir = 'web_portal/assets/cambridge-speaking' }
)

$speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    try { $speech.SelectVoice('Microsoft Zira Desktop') } catch {}
    foreach ($pair in $pairs) {
        $jsonPath = Join-Path $PSScriptRoot $pair.json
        if (-not (Test-Path -LiteralPath $jsonPath)) { continue }
        $items = Get-Content -Raw -Encoding UTF8 $jsonPath | ConvertFrom-Json
        $directory = Join-Path (Split-Path $PSScriptRoot) $pair.dir
        New-Item -Force -ItemType Directory $directory | Out-Null
        foreach ($text in $items) {
            $bytes = [Text.Encoding]::UTF8.GetBytes([string]$text)
            $hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($bytes)).Replace('-','').ToLowerInvariant()
            $path = Join-Path $directory "$hash.wav"
            if (Test-Path -LiteralPath $path) { continue }
            $temp = "$path.$PID.tmp"
            $speech.SetOutputToWaveFile($temp)
            $speech.Speak([string]$text)
            $speech.SetOutputToNull()
            Move-Item -LiteralPath $temp -Destination $path
        }
        Write-Output "Rendered synthetic WAV prompts for $($pair.json) into $($pair.dir)"
    }
} finally {
    $speech.Dispose()
}
