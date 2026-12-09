"""Export studio-grade Chibi ZOLA Avatar across Web, PWA, Favicon, and Android Mipmap + Adaptive Icons."""
from __future__ import annotations

import argparse
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(r"E:\Zopalish_ULTRA")
BRAND_DIR = ROOT / "frontend_next" / "public" / "assets" / "brand"
ZOLA_DIR = ROOT / "frontend_next" / "public" / "assets" / "zola"
RES_DIR = ROOT / "android_app" / "app" / "src" / "main" / "res"

MIPMAPS = {
    "mipmap-mdpi": 48,
    "mipmap-hdpi": 72,
    "mipmap-xhdpi": 96,
    "mipmap-xxhdpi": 144,
    "mipmap-xxxhdpi": 192,
}

MIPMAP_FOREGROUND = {
    "mipmap-mdpi": 108,
    "mipmap-hdpi": 162,
    "mipmap-xhdpi": 216,
    "mipmap-xxhdpi": 324,
    "mipmap-xxxhdpi": 432,
}


def make_square(img: Image.Image, size: int) -> Image.Image:
    rgb = img.convert("RGBA")
    w, h = rgb.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    cropped = rgb.crop((left, top, left + side, top + side))
    return cropped.resize((size, size), Image.Resampling.LANCZOS)


def make_circle_masked(img: Image.Image, size: int) -> Image.Image:
    sq = make_square(img, size)
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(sq, (0, 0), mask)
    return out


def make_adaptive_foreground(img: Image.Image, size: int) -> Image.Image:
    """Place square Chibi ZOLA centered inside Android 72/108 safe-zone with mint backdrop fill."""
    safe_px = max(1, int(round(size * 0.70)))
    fg = make_square(img, safe_px)
    canvas = Image.new("RGBA", (size, size), (78, 197, 165, 255))
    off = (size - safe_px) // 2
    canvas.paste(fg, (off, off), fg)
    return canvas


def make_transparent_cutout(img: Image.Image, size: int = 512) -> Image.Image:
    sq = make_square(img, size)
    rgba = np.array(sq, dtype=np.uint8)
    r, g, b = rgba[:, :, 0].astype(np.int16), rgba[:, :, 1].astype(np.int16), rgba[:, :, 2].astype(np.int16)
    min_c = np.minimum(np.minimum(r, g), b)
    chroma = np.maximum(np.maximum(r, g), b) - min_c
    lum = (r + g + b) // 3
    cand_bg = (min_c >= 228) & (chroma <= 22) & (lum >= 232)

    bg = np.zeros((size, size), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(size):
        for y in (0, size - 1):
            if cand_bg[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    for y in range(size):
        for x in (0, size - 1):
            if cand_bg[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < size and 0 <= nx < size and not bg[ny, nx] and cand_bg[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))

    bg = bg | ((min_c >= 244) & (chroma <= 8))
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    alpha_soft = Image.fromarray(alpha, mode="L").filter(ImageFilter.GaussianBlur(radius=0.8))
    out = Image.fromarray(rgba, mode="RGBA")
    out.putalpha(alpha_soft)
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", required=True, help="Path to approved chibi avatar image")
    parser.add_argument(
        "--cutout-src",
        default=str(ROOT / "art" / "zola-studio" / "concepts" / "zola_chibi_fullbody_ref.jpg"),
        help="Path to fullbody white-bg image for transparent cutout PNG",
    )
    args = parser.parse_args()

    src_path = Path(args.src)
    if not src_path.is_file():
        raise FileNotFoundError(f"Source avatar not found: {src_path}")

    img = Image.open(src_path)

    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    ZOLA_DIR.mkdir(parents=True, exist_ok=True)

    # Web & PWA Icons
    make_square(img, 512).save(BRAND_DIR / "icon-512.png", format="PNG", optimize=True)
    make_square(img, 512).save(BRAND_DIR / "zopa-official-avatar.png", format="PNG", optimize=True)
    cutout_path = Path(args.cutout_src)
    if cutout_path.is_file():
        make_transparent_cutout(Image.open(cutout_path), 512).save(
            BRAND_DIR / "zopa-official-cutout.png", format="PNG", optimize=True
        )
    make_square(img, 192).save(BRAND_DIR / "icon-192.png", format="PNG", optimize=True)
    make_square(img, 32).save(BRAND_DIR / "favicon-32.png", format="PNG", optimize=True)
    make_square(img, 48).save(
        BRAND_DIR / "favicon.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48)],
    )
    make_square(img, 48).save(
        ROOT / "frontend_next" / "public" / "favicon.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48)],
    )

    # Mascot 2D high-res runtime masters
    make_square(img, 512).save(ZOLA_DIR / "zola_master_512.webp", format="WEBP", quality=92, method=6)
    make_square(img, 256).save(ZOLA_DIR / "zola_master_256.webp", format="WEBP", quality=92, method=6)

    # Android Launcher Mipmaps + API 26+ Adaptive Icons
    for folder, px in MIPMAPS.items():
        d = RES_DIR / folder
        if d.is_dir():
            make_square(img, px).save(d / "ic_launcher.png", format="PNG", optimize=True)
            make_circle_masked(img, px).save(d / "ic_launcher_round.png", format="PNG", optimize=True)
            fg_px = MIPMAP_FOREGROUND[folder]
            make_adaptive_foreground(img, fg_px).save(d / "ic_launcher_foreground.png", format="PNG", optimize=True)

    values_dir = RES_DIR / "values"
    values_dir.mkdir(parents=True, exist_ok=True)
    (values_dir / "ic_launcher_colors.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<resources>\n'
        '    <color name="ic_launcher_zola_bg">#4EC5A5</color>\n'
        '</resources>\n',
        encoding="utf-8",
    )

    anydpi_dir = RES_DIR / "mipmap-anydpi-v26"
    anydpi_dir.mkdir(parents=True, exist_ok=True)
    adaptive_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@color/ic_launcher_zola_bg" />\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground" />\n'
        '</adaptive-icon>\n'
    )
    (anydpi_dir / "ic_launcher.xml").write_text(adaptive_xml, encoding="utf-8")
    (anydpi_dir / "ic_launcher_round.xml").write_text(adaptive_xml, encoding="utf-8")

    print("EXPORTED_CHIBI_AVATARS_OK")


if __name__ == "__main__":
    main()
