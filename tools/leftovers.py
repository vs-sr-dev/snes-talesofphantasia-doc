#!/usr/bin/env python3
"""Look for the small archaeological traces a finished cartridge leaves behind.

Reports, for any ROM image:

* runs of $EA (65816 NOP) long enough to be padding rather than timing;
* runs of $00 / $FF filler, and how much of the image is unused tail;
* duplicated 64 KiB banks;
* the ASCII the image contains at all.

Usage:  leftovers.py <rom> [--nop-min N]
"""
import sys
import os
import re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, SNES_ENV


def runs_of(d, value, minlen):
    out = []
    i = 0
    n = len(d)
    while i < n:
        if d[i] == value:
            j = i
            while j < n and d[j] == value:
                j += 1
            if j - i >= minlen:
                out.append((i, j - i))
            i = j
        else:
            i += 1
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else rom_path(SNES_ENV)
    d = load(path)
    nopmin = 8
    if "--nop-min" in sys.argv:
        nopmin = int(sys.argv[sys.argv.index("--nop-min") + 1], 0)

    print("# %s : %d bytes\n" % (os.path.basename(path), len(d)))

    nops = runs_of(d, 0xEA, nopmin)
    print("## $EA (NOP) runs of %d bytes or more : %d runs, %d bytes total"
          % (nopmin, len(nops), sum(l for _, l in nops)))
    for off, length in sorted(nops, key=lambda x: -x[1])[:20]:
        print("   0x%06X  %4d bytes" % (off, length))

    print("\n## filler")
    for val in (0x00, 0xFF):
        r = runs_of(d, val, 256)
        print("   $%02X runs >= 256 bytes : %d runs, %d bytes"
              % (val, len(r), sum(l for _, l in r)))
    tail = 0
    while tail < len(d) and d[len(d) - 1 - tail] in (0x00, 0xFF):
        tail += 1
    print("   trailing filler at the end of the image : %d bytes (%.2f%%)"
          % (tail, 100.0 * tail / len(d)))

    print("\n## duplicated 64 KiB banks")
    seen = {}
    dups = 0
    for off in range(0, len(d) - 0xFFFF, 0x10000):
        h = hash(d[off:off + 0x10000])
        if h in seen:
            print("   0x%06X is identical to 0x%06X" % (off, seen[h]))
            dups += 1
        else:
            seen[h] = off
    if not dups:
        print("   none")

    print("\n## printable ASCII runs of 8 characters or more that look like words")
    word = re.compile(r"[A-Za-z]{4,}")
    n = 0
    for m in re.finditer(rb"[\x20-\x7e]{8,}", d):
        s = m.group().decode("ascii")
        if not word.search(s):
            continue
        if sum(1 for c in s if c.isalnum() or c in " .,-_/:") < len(s) * 0.85:
            continue
        print("   0x%06X  %s" % (m.start(), s))
        n += 1
    print("   (%d runs)" % n)


if __name__ == "__main__":
    main()
