#!/usr/bin/env python3
"""Find directories of packed blocks in the SNES image.

A directory is a run of three-byte long addresses (u16 offset, u8 bank) in
which every slot is either

  * a **block**  — the address decodes as a block the codec in top_lzss.py
    understands, to within the one-byte overshoot documented in docs/04; or
  * a **null**   — `$00:0000`, an unused slot.

The run ends at the first slot that is neither.  Requiring the populated slots
to decode is a strong filter: for random bytes the target byte has to be one of
four type codes, the two size fields have to be sane, and the stream then has
to inflate to exactly the declared size.

Allowing null slots matters.  The engine's tables are **sparse** — the slot
index is the resource id, and ids that were never assigned stay `$00:0000` — so
a scanner that demands consecutive valid entries splits one real table into
unrecognisable fragments.

Usage:  dir_scan.py <rom> [--min 5] [--stride 3] [--verbose]

`--min` counts populated slots, not total slots.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, SNES_ENV
from top_lzss import parse_header, decode, BlockError

NULL, BLOCK, BAD = 0, 1, 2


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


def slot(d, e, cache):
    off = d[e] | (d[e + 1] << 8)
    bank = d[e + 2]
    if off == 0 and bank == 0:
        return NULL, None
    fo = to_file(bank, off)
    if fo is None:
        return BAD, None
    info = block_at(d, fo, cache)
    return (BLOCK, info) if info else (BAD, None)


def scan(d, minblocks, stride, cache):
    tables = []
    e = 0
    end = len(d) - 3
    while e < end:
        kind, info = slot(d, e, cache)
        if kind == BAD:
            e += 1
            continue
        entries = []
        j = e
        while j < end:
            k, i2 = slot(d, j, cache)
            if k == BAD:
                break
            entries.append((j, k, i2))
            j += stride
        blocks = [x for x in entries if x[1] == BLOCK]
        if len(blocks) >= minblocks:
            # Trailing nulls are ambiguous; report the table up to its last
            # populated slot, and note how far the null run continued.
            lastpop = max(i for i, x in enumerate(entries) if x[1] == BLOCK)
            tables.append((e, entries, lastpop))
            e = j
        else:
            e += stride if entries else 1
    return tables


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else rom_path(SNES_ENV)
    d = load(path)
    minblocks = int(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else 5
    stride = int(sys.argv[sys.argv.index("--stride") + 1]) if "--stride" in sys.argv else 3
    cache = {}
    tables = scan(d, minblocks, stride, cache)

    print("# sparse directories of packed blocks")
    print("# a slot is either a %d-byte long address that decodes as a block," % stride)
    print("# or $00:0000 meaning an unassigned resource id")
    print("# minimum %d populated slots per table\n" % minblocks)
    print("# table       slots  filled  null  target banks      unpacked bytes")
    total_blocks = 0
    for base, entries, lastpop in tables:
        used = entries[:lastpop + 1]
        blocks = [x for x in used if x[1] == BLOCK]
        nulls = len(used) - len(blocks)
        banks = sorted({(0xC0 + (x[2][0] >> 16)) if x[2][0] < 0x400000
                        else (0x40 + ((x[2][0] - 0x400000) >> 16)) for x in blocks})
        bs = "$%02X-$%02X" % (banks[0], banks[-1]) if len(banks) > 1 else "$%02X" % banks[0]
        total_blocks += len(blocks)
        print("0x%06X   %5d   %5d  %4d  %-16s %d"
              % (base, len(used), len(blocks), nulls, bs,
                 sum(x[2][3] for x in blocks)))
        if "--verbose" in sys.argv:
            for k, (off, kind, info) in enumerate(used):
                if kind == NULL:
                    print("       %4d  --" % k)
                else:
                    print("       %4d  0x%06X  type $%02X  %d -> %d"
                          % (k, info[0], info[1], info[2], info[3]))
    print("\n# %d directories, %d populated slots" % (len(tables), total_blocks))


if __name__ == "__main__":
    main()
