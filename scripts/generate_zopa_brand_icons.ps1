$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$srcPath = 'C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\.user_uploaded\media_1796470305740_bc891c84.jpg'
$brandDir = 'E:\Zopalish_ULTRA\frontend_next\public\assets\brand'
$resDir = 'E:\Zopalish_ULTRA\android_app\app\src\main\res'

New-Item -ItemType Directory -Force -Path $brandDir | Out-Null
Copy-Item -Path $srcPath -Destination (Join-Path $brandDir 'zopa-official-concept.jpg') -Force

$srcImg = [System.Drawing.Image]::FromFile($srcPath)

function Save-CroppedPng {
    param(
        [System.Drawing.Image]$Image,
        [int]$OutSize,
        [string]$OutPath,
        [bool]$RoundClip = $false
    )
    $bmp = New-Object System.Drawing.Bitmap($OutSize, $OutSize, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $g.Clear([System.Drawing.Color]::Transparent)

    if ($RoundClip) {
        $gp = New-Object System.Drawing.Drawing2D.GraphicsPath
        $gp.AddEllipse(0, 0, $OutSize, $OutSize)
        $g.SetClip($gp)
    }

    # Crop centered main Zopa dolphin portrait cleanly (cap, face, scarf, star 'Z')
    $cropRect = New-Object System.Drawing.Rectangle(270, 6, 445, 445)
    $destRect = New-Object System.Drawing.Rectangle(0, 0, $OutSize, $OutSize)
    $g.DrawImage($Image, $destRect, $cropRect, [System.Drawing.GraphicsUnit]::Pixel)

    if ($RoundClip) { $gp.Dispose() }
    $g.Dispose()
    $dir = Split-Path -Parent $OutPath
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    $bmp.Save($OutPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
}

Save-CroppedPng -Image $srcImg -OutSize 512 -OutPath (Join-Path $brandDir 'zopa-official-avatar.png')
Save-CroppedPng -Image $srcImg -OutSize 512 -OutPath (Join-Path $brandDir 'icon-512.png')
Save-CroppedPng -Image $srcImg -OutSize 192 -OutPath (Join-Path $brandDir 'icon-192.png')
Save-CroppedPng -Image $srcImg -OutSize 32  -OutPath (Join-Path $brandDir 'favicon-32.png')

# Write PNG-encoded valid multi-size ICO (32x32)
$pngBytes = [System.IO.File]::ReadAllBytes((Join-Path $brandDir 'favicon-32.png'))
$icoPath = Join-Path $brandDir 'favicon.ico'
$ms = New-Object System.IO.MemoryStream
$bw = New-Object System.IO.BinaryWriter($ms)
$bw.Write([uint16]0)        # reserved
$bw.Write([uint16]1)        # type: 1 = icon
$bw.Write([uint16]1)        # count: 1
$bw.Write([byte]32)         # width
$bw.Write([byte]32)         # height
$bw.Write([byte]0)          # colors
$bw.Write([byte]0)          # reserved
$bw.Write([uint16]1)        # planes
$bw.Write([uint16]32)       # bpp
$bw.Write([uint32]$pngBytes.Length)
$bw.Write([uint32]22)       # offset
$bw.Write($pngBytes)
$bw.Flush()
[System.IO.File]::WriteAllBytes($icoPath, $ms.ToArray())
$bw.Dispose()
$ms.Dispose()

# Android launcher mipmaps
$densities = @{
    'mipmap-mdpi'    = 48
    'mipmap-hdpi'    = 72
    'mipmap-xhdpi'   = 96
    'mipmap-xxhdpi'  = 144
    'mipmap-xxxhdpi' = 192
}
foreach ($kv in $densities.GetEnumerator()) {
    $dDir = Join-Path $resDir $kv.Key
    Save-CroppedPng -Image $srcImg -OutSize $kv.Value -OutPath (Join-Path $dDir 'ic_launcher.png') -RoundClip $false
    Save-CroppedPng -Image $srcImg -OutSize $kv.Value -OutPath (Join-Path $dDir 'ic_launcher_round.png') -RoundClip $true
}

$srcImg.Dispose()
Write-Host "ZOPA_BRAND_ICONS_OK"
