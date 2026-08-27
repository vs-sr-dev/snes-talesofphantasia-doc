#!/usr/bin/env python3
"""Decode the credit-roll table of Tales of Phantasia (SNES).

The roll lives entirely in bank $C0.  A NUL-terminated list of 16-bit
bank-local pointers at $C0:9F88 gives the display order; each pointer targets a
two-line record:

    +0  u8   width  = max(len(line1), len(line2))   used to centre both lines
    +1  u8   len(line1)
    +2       line1, NUL terminated
    ..  u8   len(line2)
    ..       line2, NUL terminated

Both lines are plain ASCII: the roll is drawn from a 2bpp font already resident
in VRAM at word address $0100, indexed straight by character code (the routine
at $C0:9930 computes `char * 8 + $0100`).

Usage:  credits.py <rom> [--table 0x9F88]
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, SNES_ENV

TABLE = 0x9F88          # bank $C0, so also the file offset


def read_line(d, off):
    n = d[off]
    s = d[off + 1:off + 1 + n].decode("ascii", "replace")
    end = off + 1 + n
    if end < len(d) and d[end] == 0:
        end += 1
    return s, end, n


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else rom_path(SNES_ENV)
    d = load(path)
    table = TABLE
    if "--table" in sys.argv:
        table = int(sys.argv[sys.argv.index("--table") + 1], 0)

    ptrs = []
    o = table
    while True:
        p = d[o] | (d[o + 1] << 8)
        if p == 0:
            break
        ptrs.append(p)
        o += 2
    print("pointer table at $C0:%04X : %d entries, NUL terminated at $C0:%04X"
          % (table, len(ptrs), o))
    print()
    print("# order  record   width  line 1 / line 2")
    lo = min(ptrs)
    hi = 0
    for i, p in enumerate(ptrs):
        width = d[p]
        l1, nxt, n1 = read_line(d, p + 1)
        l2, end, n2 = read_line(d, nxt)
        hi = max(hi, end)
        flag = "" if width == max(n1, n2) else "   <-- width != max(len1,len2)"
        print("  %2d    $%04X    %2d    %-24s %s%s" % (i, p, width, l1, l2, flag))
    print()
    print("records occupy $C0:%04X-$C0:%04X (%d bytes)" % (lo, hi - 1, hi - lo))


if __name__ == "__main__":
    main()
