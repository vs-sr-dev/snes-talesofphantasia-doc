#!/usr/bin/env python3
"""Find directories of packed blocks in the SNES image.

A directory here is a run of three-byte long addresses (u16 offset, u8 bank)
where *every* entry resolves to a block the codec in tools/top_lzss.py can
decode.  Requiring the whole run to decode is a strong filter: random data
almost never produces a long run of valid block headers.

Usage:  dir_scan.py <rom> [--min 8] [--stride 3]
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, SNES_ENV
from top_lzss import parse_header, decode, BlockError


def to_file(bank, off):
    if 0xC0 <= bank <= 0xFF:
        return ((bank - 0xC0) << 16) | off
    if 0x40 <= bank <= 0x7D:
        return 0x400000 | ((bank - 0x40) << 16) | off
    return None


def block_at(d, fo, cache):
    """Decode the block at fo, memoised; None if it is not a block."""
    if fo in cache:
        return cache[fo]
    ok = None
    if 0 <= fo and fo + 9 < len(d) and d[fo] in (0x80, 0x81, 0x82, 0x83):
        try:
            t, p, u = parse_header(d, fo)
            if 8 <= p <= 0xFF00 and 8 <= u <= 0x10000 and fo + 9 + p <= len(d):
                _, _, out = decode(d, fo)
                if abs(len(out) - u) <= 1:
                    ok = (fo, t, p, u)
        except BlockError:
            ok = None
    cache[fo] = ok
    return ok


def entry_ok(d, e, cache):
    off = d[e] | (d[e + 1] << 8)
    fo = to_file(d[e + 2], off)
    return None if fo is None else block_at(d, fo, cache)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else rom_path(SNES_ENV)
    d = load(path)
    minrun = int(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else 8
    stride = int(sys.argv[sys.argv.index("--stride") + 1]) if "--stride" in sys.argv else 3
    cache = {}
    print("# runs of at least %d consecutive %d-byte long addresses whose targets"
          % (minrun, stride))
    print("# all decode as blocks")
    print("# table       entries  target banks                 unpacked bytes")
    found = 0
    e = 0
    n = len(d) - 3
    while e < n:
        if entry_ok(d, e, cache) is None:
            e += 1
            continue
        j = e
        rows = []
        while j < n:
            r = entry_ok(d, j, cache)
            if r is None:
                break
            rows.append(r)
            j += stride
        if len(rows) >= minrun:
            banks = sorted({0xC0 + (r[0] >> 16) if r[0] < 0x400000
                            else 0x40 + ((r[0] - 0x400000) >> 16) for r in rows})
            bs = "$%02X-$%02X" % (banks[0], banks[-1]) if len(banks) > 1 else "$%02X" % banks[0]
            print("0x%06X   %6d   %-26s %d"
                  % (e, len(rows), bs, sum(r[3] for r in rows)))
            found += 1
            e = j
        else:
            e += 1
    print("\n# %d directories" % found)


if __name__ == "__main__":
    main()
