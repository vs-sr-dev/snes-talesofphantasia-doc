#!/usr/bin/env python3
"""Block-entropy / content map of a ROM image.

Prints one line per block with Shannon entropy, the share of $00 and $FF bytes
and a coarse guess at what the block holds.  Used to find the boundaries of the
code, graphics, audio and script regions without any prior knowledge.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, entropy, SNES_ENV

BLOCK = 0x8000


def classify(e, zero, ff, buf):
    if zero > 0.97:
        return "blank ($00 fill)"
    if ff > 0.97:
        return "blank ($FF fill)"
    if e > 7.6:
        return "compressed / packed"
    if e > 6.5:
        return "packed or dense data"
    if e < 3.0:
        return "sparse table / repetitive"
    hi = sum(1 for b in buf if b >= 0x80) / len(buf)
    if 4.0 <= e <= 6.4 and hi < 0.35:
        return "code or text-ish"
    return "data"


def main():
    path = rom_path(SNES_ENV)
    d = load(path)
    size = int(os.environ.get("TOP_BLOCK") or hex(BLOCK), 0)
    print("# %s  (%d bytes, block %d)" % (os.path.basename(path), len(d), size))
    print("# offset    entropy  %00    %FF    guess")
    runs = []
    for off in range(0, len(d), size):
        buf = d[off:off + size]
        e = entropy(buf)
        z = buf.count(0) / len(buf)
        f = buf.count(0xFF) / len(buf)
        g = classify(e, z, f, buf)
        print("0x%06X   %5.2f   %5.1f%% %5.1f%%  %s" % (off, e, z * 100, f * 100, g))
        if runs and runs[-1][2] == g:
            runs[-1][1] = off + len(buf)
        else:
            runs.append([off, off + len(buf), g])
    print("\n# merged regions")
    for a, b, g in runs:
        print("0x%06X-0x%06X  %7d bytes  %s" % (a, b - 1, b - a, g))


if __name__ == "__main__":
    main()
