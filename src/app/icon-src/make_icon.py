"""Draws app/icon.png (1024 px) from the lipa logo, laid out like a macOS app icon: an 824 px rounded tile with a soft shadow on
a transparent canvas, so it sits the same size as other apps in the Dock. Then: npx tauri icon icon.png (in app/).
Run: python app/icon-src/make_icon.py   (needs Pillow)"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

S = 4  # Drawn 4x larger, then scaled down: smooth edges
SIZE, TILE, RADIUS = 1024 * S, 824 * S, 185 * S
OFF = (SIZE - TILE) // 2
BARS = [(10, 27, 12), (19.5, 15, 30), (28.5, 22, 28), (37.5, 15, 30), (47, 27, 12)]  # x, y, height in the 64-unit logo

# The tile: the logo's diagonal gradient, indigo to violet
grad = Image.new("RGBA", (TILE, TILE))
a, b = (0x4F, 0x46, 0xE5), (0x7C, 0x3A, 0xED)
px = grad.load()
for y in range(0, TILE, S):
    for x in range(0, TILE, S):
        t = (x + y) / (2 * TILE)
        c = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)
        for dy in range(S):
            for dx in range(S):
                px[x + dx, y + dy] = c
mask = Image.new("L", (TILE, TILE), 0)
ImageDraw.Draw(mask).rounded_rectangle((0, 0, TILE - 1, TILE - 1), RADIUS, fill=255)

icon = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
shadow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
ImageDraw.Draw(shadow).rounded_rectangle((OFF, OFF + 10 * S, OFF + TILE, OFF + TILE + 10 * S), RADIUS, fill=(0, 0, 0, 70))
icon.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(14 * S)))
icon.paste(grad, (OFF, OFF), mask)

# The bars, white, scaled from the logo
unit = TILE / 64
draw = ImageDraw.Draw(icon)
for x, y, h in BARS:
    x0, y0 = OFF + x * unit, OFF + y * unit
    draw.rounded_rectangle((x0, y0, x0 + 7 * unit, y0 + h * unit), 3.5 * unit, fill=(255, 255, 255, 255))

out = Path(__file__).resolve().parent.parent / "icon.png"
icon.resize((1024, 1024), Image.LANCZOS).save(out)
print(f"Wrote {out}")
