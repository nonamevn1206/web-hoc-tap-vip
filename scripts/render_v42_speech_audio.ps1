$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech

$manifestPath = Join-Path $PSScriptRoot 'v42_speech_manifest.json'
if (-not (Test-Path -LiteralPath $manifestPath)) {
    throw "Missing speech manifest: $manifestPath"
}

$items = Get-Content -Raw -Encoding UTF8 $manifestPath | ConvertFrom-Json
$outDir = Join-Path (Split-Path $PSScriptRoot) 'web_portal\assets\v42-speech'
New-Item -Force -ItemType Directory $outDir | Out-Null

$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$rendered = 0
$skipped = 0
try {
    foreach ($it in $items) {
        $wavPath = Join-Path $outDir $it.filename
        if ((Test-Path -LiteralPath $wavPath) -and ((Get-Item -LiteralPath $wavPath).Length -gt 1200)) {
            $skipped++
            continue
        }
        $voiceName = if ($it.voice -eq 'David') { 'Microsoft David Desktop' } else { 'Microsoft Zira Desktop' }
        try { $synth.SelectVoice($voiceName) } catch {}
        $synth.Rate = 0
        $tmp = "$wavPath.$PID.tmp"
        $synth.SetOutputToWaveFile($tmp)
        $synth.Speak([string]$it.text)
        $synth.SetOutputToNull()
        Move-Item -Force -LiteralPath $tmp -Destination $wavPath
        $rendered++
    }
    Write-Output "SAPI_SPEECH_DONE rendered=$rendered skipped=$skipped dir=$outDir"
} finally {
    $synth.Dispose()
}
