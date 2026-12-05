#!/usr/bin/env python3
"""Generate the OpenAdd PNG icons from the OpenAdd mark.

The PNGs (icon16/32/48/128.png) are generated artifacts, not source:
they are derived from extension/icons/icon.svg and are intentionally
NOT committed to git (see .gitignore). Run this before packaging or
loading the extension in Safari/Xcode if the PNGs are missing:

    python3 scripts/generate-icons.py

With --appicon it also writes the Xcode AppIcon set
(xcode/App/Assets.xcassets/AppIcon.appiconset/), which IS committed
as part of the Xcode project:

    python3 scripts/generate-icons.py --appicon

The mark (v1.0.0, "Open Add"): a rounded square filled with a deep
indigo-to-violet gradient (the Addons palette), carrying a large
white rounded "+" — the "Add". The right arm of the plus has a
V-shaped notch cut out of its end, so the arm opens like a door —
the "Open". The notch is a real cut-out (the gradient shows through
it), drawn by subtracting a triangle from the plus mask.

The AppIcon set is SINGLE SIZE (one 1024 source per appearance) —
the only shape in which actool accepts luminosity (dark) variants
(see the v0.5.1 history in docs/ui-redesign.md). Light and dark
variants share the white plus; the dark variant uses a deeper
indigo-to-violet gradient. Contents.json lists exactly two entries,
both idiom universal / platform ios / size 1024x1024, the dark one
tagged luminosity dark — the shape Xcode itself writes.

Requires Pillow (pip install pillow). Drawing is done at 4x
supersampling and downscaled with LANCZOS for smooth edges.
"""
import json
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw
except ImportError:
    print("generate-icons.py: Pillow is required (pip install pillow)", file=sys.stderr)
    sys.exit(1)

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / "extension" / "icons"
APPICON = ROOT / "xcode" / "App" / "Assets.xcassets" / "AppIcon.appiconset"
ICON_SOURCE = ROOT / "IconSource"
SIZES = (16, 32, 48, 128)
SS = 4  # supersampling factor

WHITE = (255, 255, 255, 255)

# Deep indigo -> violet gradients (diagonal, top-left -> bottom-right).
LIGHT_GRADIENT = ((0x2E, 0x2A, 0xA6), (0x7C, 0x3A, 0xED))   # indigo -> violet
DARK_GRADIENT = ((0x1E, 0x1B, 0x4B), (0x4C, 0x1D, 0x95))    # deeper variant

# Plus geometry in 128-space. Bar thickness 22, centred at 64,64.
# Vertical bar:   x 53..75, y 29..99
# Horizontal bar: x 29..99, y 53..75
# Notch: triangle (99,53) (99,75) (83,64) cut out of the right arm's end.
PLUS_RADIUS_128 = 11


def gradient(size: int, stops) -> Image.Image:
    """Diagonal two-stop gradient at `size` x `size`."""
    (r1, g1, b1), (r2, g2, b2) = stops
    small = 256
    g = Image.new("RGB", (small, small))
    px = g.load()
    for y in range(small):
        for x in range(small):
            t = (x + y) / (2 * (small - 1))
            px[x, y] = (round(r1 + (r2 - r1) * t),
                        round(g1 + (g2 - g1) * t),
                        round(b1 + (b2 - b1) * t))
    return g.resize((size, size), Image.LANCZOS)


def plus_mask(size: int) -> Image.Image:
    """White-on-black mask of the plus with the notch cut out."""
    s = size / 128.0
    mask = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(mask)
    r = PLUS_RADIUS_128 * s
    d.rounded_rectangle([53 * s, 29 * s, 75 * s, 99 * s], radius=r, fill=255)
    d.rounded_rectangle([29 * s, 53 * s, 99 * s, 75 * s], radius=r, fill=255)
    # Cut the V notch out of the right arm's end (the "Open").
    d.polygon([(99 * s, 53 * s), (99 * s, 75 * s), (83 * s, 64 * s)], fill=0)
    return mask


def draw_mark(size: int, stops=LIGHT_GRADIENT, rounded: bool = True) -> Image.Image:
    """Draw the mark at the requested pixel size (supersampled).

    rounded=True gives the extension-icon tile (transparent corners,
    squircle radius 28/128); rounded=False gives the full-bleed
    AppIcon square (iOS applies its own mask).
    """
    big = size * SS
    img = gradient(big, stops).convert("RGBA")
    if rounded:
        tile_mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(tile_mask).rounded_rectangle(
            [0, 0, big, big], radius=round(28 * big / 128), fill=255)
        out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        out.paste(img, (0, 0), tile_mask)
        img = out
    img.paste(Image.new("RGBA", (big, big), WHITE), (0, 0), plus_mask(big))
    return img.resize((size, size), Image.LANCZOS)


def write_extension_icons() -> None:
    ICONS.mkdir(parents=True, exist_ok=True)
    base = draw_mark(512)
    for size in SIZES:
        out = ICONS / f"icon{size}.png"
        img = base.resize((size, size), Image.LANCZOS)
        img.save(out, "PNG")
        print(f"wrote {out.relative_to(ROOT)} ({size}x{size})")


def write_appicon() -> None:
    """Write the Xcode AppIcon set as SINGLE SIZE (one 1024 source per
    appearance) — the only shape in which actool accepts luminosity
    (dark) variants. See docs/ui-redesign.md (v0.5.1) for the history:
    per-size sets with luminosity-tagged entries made actool compile
    NO icon at all. Only the two 1024 masters are written here.
    """
    APPICON.mkdir(parents=True, exist_ok=True)
    light = draw_mark(1024, LIGHT_GRADIENT, rounded=False).convert("RGB")
    dark = draw_mark(1024, DARK_GRADIENT, rounded=False).convert("RGB")
    light.save(APPICON / "AppIcon-1024.png", "PNG")
    print(f"wrote {APPICON.relative_to(ROOT)}/AppIcon-1024.png "
          "(1024x1024, light)")
    dark.save(APPICON / "AppIcon-1024-dark.png", "PNG")
    print(f"wrote {APPICON.relative_to(ROOT)}/AppIcon-1024-dark.png "
          "(1024x1024, dark)")
    contents = {
        "images": [
            {
                "filename": "AppIcon-1024.png",
                "idiom": "universal",
                "platform": "ios",
                "size": "1024x1024",
            },
            {
                "appearances": [
                    {"appearance": "luminosity", "value": "dark"}
                ],
                "filename": "AppIcon-1024-dark.png",
                "idiom": "universal",
                "platform": "ios",
                "size": "1024x1024",
            },
        ],
        "info": {"author": "xcode", "version": 1},
    }
    (APPICON / "Contents.json").write_text(
        json.dumps(contents, indent=2) + "\n")
    print(f"wrote {APPICON.relative_to(ROOT)}/Contents.json "
          "(2 images, single size)")


def write_icon_source() -> None:
    """Write the master artwork copies + a preview under IconSource/.

    icon-1024.png is the full-bleed light master; icon-preview.png is
    the rounded tile on a plain white background at 1024, for showing
    to humans. The vector master is IconSource/icon.svg (same design
    as extension/icons/icon.svg).
    """
    ICON_SOURCE.mkdir(parents=True, exist_ok=True)
    master = draw_mark(1024, LIGHT_GRADIENT, rounded=False).convert("RGB")
    master.save(ICON_SOURCE / "icon-1024.png", "PNG")
    print(f"wrote {ICON_SOURCE.relative_to(ROOT)}/icon-1024.png (1024x1024)")
    preview = Image.new("RGB", (1024, 1024), (255, 255, 255))
    tile = draw_mark(880, LIGHT_GRADIENT, rounded=True)
    preview.paste(tile, (72, 72), tile)
    preview.save(ICON_SOURCE / "icon-preview.png", "PNG")
    print(f"wrote {ICON_SOURCE.relative_to(ROOT)}/icon-preview.png (1024x1024)")


def main() -> None:
    write_extension_icons()
    write_icon_source()
    if "--appicon" in sys.argv[1:]:
        write_appicon()


if __name__ == "__main__":
    main()
