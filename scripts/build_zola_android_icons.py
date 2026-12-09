"""Generate full-bleed seamless Chibi Saola Android launcher icons (adaptive foreground + legacy square/round) and QA preview."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(r"E:\Zopalish_ULTRA")
AVATAR_SRC = ROOT / "art" / "zola-studio" / "concepts" / "zola_chibi_avatar_master.png"
ANDROID_RES = ROOT / "android_app" / "app" / "src" / "main" / "res"
COLORS_XML = ANDROID_RES / "values" / "ic_launcher_colors.xml"
QA_PREVIEW = ROOT / "art" / "zola-studio" / "qa" / "android_launcher_icon_qa.png"

DENSITIES = {
    "mipmap-mdpi": (48, 108),
    "mipmap-hdpi": (72, 162),
    "mipmap-xhdpi": (96, 216),
    "mipmap-xxhdpi": (144, 324),
    "mipmap-xxxhdpi": (192, 432),
}


def build_masters() -> tuple[Image.Image, Image.Image, str]:
    src = Image.open(AVATAR_SRC).convert("RGBA")
    arr = np.array(src, dtype=np.float32)

    # Sample top + side border edges to get true outer radial emerald-teal corner color
    border_pixels = np.concatenate(
        [
            arr[:4, :, :3].reshape(-1, 3),
            arr[:, :4, :3].reshape(-1, 3),
            arr[:, -4:, :3].reshape(-1, 3),
        ],
        axis=0,
    )
    edge_rgb = np.median(border_pixels, axis=0)
    bg_hex = "#{:02X}{:02X}{:02X}".format(int(edge_rgb[0]), int(edge_rgb[1]), int(edge_rgb[2]))

    # Center radial glow tone from outer halo near portrait
    center_rgb = np.clip(edge_rgb + np.array([44.0, 58.0, 50.0]), 0, 255)

    # 1. Adaptive 108dp master (432x432) with full-bleed radial fill & feathered portrait inside safe zone
    fg_size = 432
    yy, xx = np.mgrid[0:fg_size, 0:fg_size].astype(np.float32)
    dist = np.hypot(xx - (fg_size - 1) / 2.0, yy - (fg_size - 1) / 2.0) / (fg_size * 0.5)
    t_bg = np.clip(1.0 - dist, 0.0, 1.0) ** 1.25
    bg_canvas = np.zeros((fg_size, fg_size, 4), dtype=np.float32)
    for c in range(3):
        bg_canvas[:, :, c] = edge_rgb[c] + (center_rgb[c] - edge_rgb[c]) * t_bg
    bg_canvas[:, :, 3] = 255.0

    # Resize portrait cleanly inside adaptive safe zone (71% = 308px, slight +12px Y offset for crisp horns)
    inset = 308
    port = src.resize((inset, inset), Image.Resampling.LANCZOS)
    p_arr = np.array(port, dtype=np.float32)

    # Feather only outer 18% rim (r=0.82..0.99) so horn tips, ears & collar stay 100% razor-sharp!
    py, px = np.mgrid[0:inset, 0:inset].astype(np.float32)
    nx = (px - (inset - 1) / 2.0) / (inset * 0.5)
    ny = (py - (inset - 1) / 2.0) / (inset * 0.5)
    pr = np.hypot(nx, ny)
    feather = np.clip((0.99 - pr) / (0.99 - 0.82), 0.0, 1.0)
    feather = feather * feather * (3.0 - 2.0 * feather)
    p_arr[:, :, 3] *= feather

    ox = (fg_size - inset) // 2
    oy = (fg_size - inset) // 2 + 12

    out_fg = Image.fromarray(bg_canvas.astype(np.uint8), mode="RGBA")
    out_fg.alpha_composite(Image.fromarray(p_arr.astype(np.uint8), mode="RGBA"), (ox, oy))

    # 2. Legacy square icon master (512x512) - crop/fill cleanly edge-to-edge (no squished safe-zone margin)
    sq_master = src.resize((512, 512), Image.Resampling.LANCZOS)
    return out_fg, sq_master, bg_hex


def render_masked_preview(fg: Image.Image, sq: Image.Image, qa_path: Path) -> None:
    """Render 4 common Android launcher mask simulations + square/round legacy previews."""
    qa_path.parent.mkdir(parents=True, exist_ok=True)
    # Center-crop adaptive 432x432 to inner 72dp visible viewport (288x288 out of 432x432)
    vp = 288
    margin = (432 - vp) // 2
    visible = fg.crop((margin, margin, margin + vp, margin + vp)).resize((192, 192), Image.Resampling.LANCZOS)

    sheet = Image.new("RGBA", (192 * 5 + 48, 250), (24, 28, 34, 255))
    draw = ImageDraw.Draw(sheet)

    def apply_shape(img: Image.Image, kind: str) -> Image.Image:
        m = Image.new("L", (192, 192), 0)
        md = ImageDraw.Draw(m)
        if kind == "circle":
            md.ellipse([4, 4, 187, 187], fill=255)
        elif kind == "rounded":
            md.rounded_rectangle([4, 4, 187, 187], radius=42, fill=255)
        elif kind == "squircle":
            # Superellipse n=4
            yy, xx = np.mgrid[0:192, 0:192].astype(np.float32)
            nx = np.abs(xx - 95.5) / 92.0
            ny = np.abs(yy - 95.5) / 92.0
            inside = ((nx ** 4 + ny ** 4) <= 1.0).astype(np.uint8) * 255
            m = Image.fromarray(inside, mode="L")
        elif kind == "teardrop":
            md.rounded_rectangle([4, 4, 187, 187], radius=90, fill=255)
            md.rectangle([96, 96, 187, 187], fill=255)
            md.rounded_rectangle([96, 96, 187, 187], radius=24, fill=255)
        else:
            md.rectangle([0, 0, 191, 191], fill=255)
        out = img.copy()
        out.putalpha(m)
        return out

    labels = [
        ("Adaptive Circle", apply_shape(visible, "circle")),
        ("Adaptive Squircle", apply_shape(visible, "squircle")),
        ("Adaptive Rounded", apply_shape(visible, "rounded")),
        ("Adaptive Full 108dp", fg.resize((192, 192), Image.Resampling.LANCZOS)),
        ("Legacy Square 192", sq.resize((192, 192), Image.Resampling.LANCZOS)),
    ]
    for i, (label, icon) in enumerate(labels):
        x = 8 + i * 200
        sheet.alpha_composite(icon, (x, 12))
        draw.text((x + 12, 214), label, fill=(226, 232, 240, 255))

    sheet.save(qa_path, "PNG")


def main() -> int:
    if not AVATAR_SRC.is_file():
        raise FileNotFoundError(f"Missing avatar master: {AVATAR_SRC}")

    fg_master, sq_master, bg_hex = build_masters()
    COLORS_XML.parent.mkdir(parents=True, exist_ok=True)
    COLORS_XML.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<resources>\n"
        f'    <color name="ic_launcher_zola_bg">{bg_hex}</color>\n'
        "</resources>\n",
        encoding="utf-8",
    )

    for folder, (legacy_px, fg_px) in DENSITIES.items():
        out_dir = ANDROID_RES / folder
        out_dir.mkdir(parents=True, exist_ok=True)

        fg_resized = fg_master.resize((fg_px, fg_px), Image.Resampling.LANCZOS)
        fg_resized.save(out_dir / "ic_launcher_foreground.png", "PNG")

        sq_resized = sq_master.resize((legacy_px, legacy_px), Image.Resampling.LANCZOS)
        sq_resized.save(out_dir / "ic_launcher.png", "PNG")

        # Legacy round icon uses slightly scaled adaptive viewport clipped smoothly to a circle
        rnd = Image.new("RGBA", (legacy_px, legacy_px), (0, 0, 0, 0))
        mask = Image.new("L", (legacy_px, legacy_px), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, legacy_px - 1, legacy_px - 1], fill=255)
        rnd_src = sq_master.resize((legacy_px, legacy_px), Image.Resampling.LANCZOS)
        rnd.paste(rnd_src, (0, 0), mask)
        rnd.save(out_dir / "ic_launcher_round.png", "PNG")

        print(f"Updated {folder}: ic_launcher={legacy_px}px, foreground={fg_px}px")

    render_masked_preview(fg_master, sq_master, QA_PREVIEW)
    print(f"OK: bg_hex={bg_hex}, QA preview -> {QA_PREVIEW}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
