#!/usr/bin/env python3
"""Render a slice of a ROM (or of any dumped file) as tiles, in the terminal.

Supports the three formats a SNES title actually stores glyphs and graphics in:
1bpp (8 bytes per 8x8 tile), 2bpp planar and 4bpp planar.  Handy for confirming
by eye that a candidate region really is a font or a tileset.

Usage:  tileview.py <file> <offset> [--bpp 1|2|4] [--tiles N] [--cols N]
        tileview.py <file> --find-font [--glyph 16|24|32]
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import load

SHADE = " .:*#@%$"


def tile_1bpp(d, off):
    return [[(d[off + y] >> (7 - x)) & 1 for x in range(8)] for y in range(8)]


def tile_2bpp(d, off):
    rows = []
    for y in range(8):
        lo, hi = d[off + y * 2], d[off + y * 2 + 1]
        rows.append([((lo >> (7 - x)) & 1) | (((hi >> (7 - x)) & 1) << 1) for x in range(8)])
    return rows


def tile_4bpp(d, off):
    rows = []
    for y in range(8):
        lo, hi = d[off + y * 2], d[off + y * 2 + 1]
        lo2, hi2 = d[off + 16 + y * 2], d[off + 16 + y * 2 + 1]
        rows.append([((lo >> (7 - x)) & 1) | (((hi >> (7 - x)) & 1) << 1)
                     | (((lo2 >> (7 - x)) & 1) << 2) | (((hi2 >> (7 - x)) & 1) << 3)
                     for x in range(8)])
    return rows


READER = {1: (tile_1bpp, 8), 2: (tile_2bpp, 16), 4: (tile_4bpp, 32)}


def render(d, off, bpp=1, count=32, cols=16):
    fn, size = READER[bpp]
    out = []
    for base in range(0, count, cols):
        n = min(cols, count - base)
        grid = []
        for t in range(n):
            o = off + (base + t) * size
            if o + size > len(d):
                n = t
                break
            grid.append(fn(d, o))
        if not grid:
            break
        for y in range(8):
            line = ""
            for g in grid:
                line += "".join(SHADE[min(v, len(SHADE) - 1)] for v in g[y]) + "|"
            out.append(line)
        out.append("-" * (9 * len(grid)))
    return "\n".join(out)


def ink(d, off, size):
    return sum(bin(b).count("1") for b in d[off:off + size]) / (size * 8.0)


def find_font(d, glyph=16, window=64):
    """Score windows of consecutive fixed-size glyphs by how font-like they look."""
    best = []
    step = glyph
    span = glyph * window
    for off in range(0, len(d) - span, span):
        inks = [ink(d, off + i * glyph, glyph) for i in range(window)]
        filled = [v for v in inks if v > 0.02]
        if len(filled) < window * 0.7:
            continue
        avg = sum(filled) / len(filled)
        spread = max(filled) - min(filled)
        if 0.12 < avg < 0.55 and spread > 0.10:
            best.append((off, avg, len(filled)))
    return best


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    d = load(args[0])
    if "--find-font" in sys.argv:
        glyph = 16
        if "--glyph" in sys.argv:
            glyph = int(sys.argv[sys.argv.index("--glyph") + 1], 0)
        hits = find_font(d, glyph)
        print("# font-like windows, %d bytes per glyph" % glyph)
        for off, avg, n in hits:
            print("0x%06X  mean ink %.2f  %d non-blank glyphs" % (off, avg, n))
        print("\n# %d windows" % len(hits))
        return
    off = int(args[1], 0)
    bpp = int(sys.argv[sys.argv.index("--bpp") + 1]) if "--bpp" in sys.argv else 1
    count = int(sys.argv[sys.argv.index("--tiles") + 1]) if "--tiles" in sys.argv else 32
    cols = int(sys.argv[sys.argv.index("--cols") + 1]) if "--cols" in sys.argv else 16
    print(render(d, off, bpp, count, cols))


if __name__ == "__main__":
    main()
