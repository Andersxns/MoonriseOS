#!/usr/bin/env python3
"""Make the Moonrise text-mode logo from the real mark (branding/logo/moonrise-logo-black.png).

Run as the normal user:  python3 -I branding/make-ascii.py
Writes into pkgs/moonrise-release/:
  moonrise-logo.txt   fastfetch logo; $1..$4 are colour bands set in fastfetch.jsonc
  moonrise.issue      console login logo for /etc/issue.d (agetty \\e{...} colours)

Uses half-block characters so each character cell is two square pixels. The
output has no backslashes, which agetty would read as escapes.
"""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "branding", "logo", "moonrise-logo-black.png")
OUT = os.path.join(ROOT, "pkgs", "moonrise-release")
COLS = 32
BANDS = 4  # colour bands, top to bottom


def grid():
    im = Image.open(SRC).convert("RGBA")
    a = im.getchannel("A")
    a = a.crop(a.getbbox())
    rows = round(COLS * a.height / a.width)
    rows += rows % 2  # whole character cells
    # Supersample, then threshold at half coverage.
    small = a.resize((COLS, rows), Image.Resampling.BOX)
    return [[small.getpixel((x, y)) >= 128 for x in range(COLS)] for y in range(rows)]


def cells(px):
    lines = []
    for y in range(0, len(px), 2):
        top, bot = px[y], px[y + 1]
        s = "".join("█" if t and b else "▀" if t else "▄" if b else " " for t, b in zip(top, bot))
        lines.append(s.rstrip())
    return lines


def main():
    lines = cells(grid())
    n = len(lines)
    band = [min(BANDS - 1, i * BANDS // n) for i in range(n)]

    ff = []
    for i, s in enumerate(lines):
        prefix = f"${band[i] + 1}" if i == 0 or band[i] != band[i - 1] else ""
        ff.append(prefix + s)
    with open(os.path.join(OUT, "moonrise-logo.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(ff) + "\n")

    with open(os.path.join(OUT, "moonrise.issue"), "w", encoding="utf-8") as f:
        f.write("\n\\e{cyan}")
        f.write("\n".join("  " + s for s in lines))
        f.write("\\e{reset}\n\n")

    print("\n".join(lines))


if __name__ == "__main__":
    main()
