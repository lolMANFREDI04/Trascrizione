"""Genera l'icona dell'app (onda/equalizzatore ambra-teal su slate scuro).

Produce packaging/icon.ico (multi-risoluzione) e packaging/icon.png (anteprima).
Esecuzione:  python scripts/make_icon.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 256
RADIUS = 56
AMBER = (245, 166, 35, 255)
TEAL = (54, 194, 166, 255)
BG_TOP = (26, 36, 46)
BG_BOTTOM = (13, 19, 24)

OUT = Path(__file__).resolve().parent.parent / "packaging"


def _rounded_mask(size, radius):
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    return mask


def _gradient_bg(size):
    bg = Image.new("RGBA", (size, size))
    d = ImageDraw.Draw(bg)
    for y in range(size):
        t = y / size
        col = tuple(int(BG_TOP[i] * (1 - t) + BG_BOTTOM[i] * t) for i in range(3)) + (255,)
        d.line([(0, y), (size, y)], fill=col)
    return bg


def build(scale=4):
    """Disegna a risoluzione maggiore e riduce, per bordi morbidi."""
    s = SIZE * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    img.paste(_gradient_bg(s), (0, 0), _rounded_mask(s, RADIUS * scale))

    d = ImageDraw.Draw(img)
    bars = [(0.40, AMBER), (0.66, AMBER), (1.00, TEAL), (0.55, AMBER), (0.80, AMBER)]
    bw = 24 * scale
    gap = 15 * scale
    total = len(bars) * bw + (len(bars) - 1) * gap
    x = (s - total) // 2
    mid = s // 2
    span = 150 * scale
    for frac, color in bars:
        h = int(frac * span)
        d.rounded_rectangle([x, mid - h // 2, x + bw, mid + h // 2],
                            radius=bw // 2, fill=color)
        x += bw + gap

    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    icon = build()
    icon.save(OUT / "icon.png")
    icon.save(OUT / "icon.ico",
              sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("scritto:", OUT / "icon.ico")


if __name__ == "__main__":
    main()
