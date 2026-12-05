# Run with Windows PowerShell. Local staging assets; no cloud voices.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$tasks = Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot 'aptis_listening_tasks.json') | ConvertFrom-Json
$dir = Join-Path (Split-Path $PSScriptRoot) '.cache/v09/aptis-media'
New-Item -Force -ItemType Directory $dir | Out-Null
$speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    foreach ($task in $tasks) {
        foreach ($clip in $task.clips) {
            $prompt = New-Object System.Speech.Synthesis.PromptBuilder
            $lines = foreach ($turn in $clip) {
                $prompt.StartVoice("Microsoft $($turn[0]) Desktop")
                $prompt.AppendText($turn[1])
                $prompt.EndVoice()
                "$($turn[0])|$($turn[1])"
            }
            $bytes = [Text.Encoding]::UTF8.GetBytes(($lines -join "`n"))
            $hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($bytes)).Replace('-','').ToLowerInvariant()
            $out = Join-Path $dir "$hash.wav"
            if (Test-Path -LiteralPath $out) { continue }
            $tmp = "$out.$PID.tmp"
            $speech.SetOutputToWaveFile($tmp)
            $speech.Speak($prompt)
            $speech.SetOutputToNull()
            Move-Item -LiteralPath $tmp -Destination $out
        }
    }
} finally { $speech.Dispose() }
