#!/usr/bin/env python3
"""Locate BRR (SNES ADPCM) sample data inside a ROM image.

A BRR sample is a chain of 9-byte blocks: a header byte followed by eight data
bytes.  The header carries a 4-bit shift (0..12 in practice), a 2-bit filter, a
loop flag and an end flag; only the final block of a sample sets the end flag.
Scanning for long runs of plausible headers at a stride of nine finds sample
banks without needing any table.

Usage:  brr_scan.py <rom> [--min N] [--csv]
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, SNES_ENV

MAX_SHIFT = 12


def valid_header(b):
    return (b >> 4) <= MAX_SHIFT


def scan(d, minblocks=32):
    """Return [(start, end, nblocks, nsamples)] for every long BRR chain."""
    out = []
    i = 0
    n = len(d)
    while i < n - 9:
        if not valid_header(d[i]) or (d[i] & 1):
            i += 1
            continue
        j = i
        blocks = 0
        samples = 0
        while j + 9 <= n and valid_header(d[j]):
            blocks += 1
            if d[j] & 1:                 # end flag terminates one sample
                samples += 1
                j += 9
                if j + 9 > n or not valid_header(d[j]) or (d[j] & 1):
                    break
                continue
            j += 9
        if blocks >= minblocks and samples >= 1:
            out.append((i, j, blocks, samples))
            i = j
        else:
            i += 1
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else rom_path(SNES_ENV)
    d = load(path)
    minb = 32
    if "--min" in sys.argv:
        minb = int(sys.argv[sys.argv.index("--min") + 1], 0)
    runs = scan(d, minb)
    runs.sort(key=lambda r: r[1] - r[0], reverse=True)
    print("# BRR-looking regions, longest first (min %d blocks)" % minb)
    print("# start     end        bytes    blocks  samples")
    total = 0
    for a, b, blocks, samples in runs:
        total += b - a
        print("0x%06X  0x%06X  %8d  %6d  %7d" % (a, b, b - a, blocks, samples))
    print("\n# %d regions, %d bytes (%.1f%% of the image)"
          % (len(runs), total, 100.0 * total / len(d)))


if __name__ == "__main__":
    main()
