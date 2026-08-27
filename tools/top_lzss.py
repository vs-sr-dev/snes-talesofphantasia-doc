#!/usr/bin/env python3
"""Reimplementation of the Tales of Phantasia (SNES) block codec.

The decoder at $C7:F4CF handles three block types, all sharing a 9-byte header:

    +0  u8   type      $81 = LZSS, $83 = LZSS + RLE, anything else = stored
    +1  u32  packed size   (payload byte count)
    +5  u32  unpacked size
    +9       payload

$81 / $83 payload is a byte-aligned LZSS stream.  A control byte is fetched
whenever the shift register runs out; bits are consumed LSB-first.

    bit = 1   emit one literal byte
    bit = 0   two-byte reference:
                 b0 = distance low 8 bits
                 b1 = (length-3) << 4 | distance high 4 bits
              distance is 12 bits and counted back from the current output
              position; length is 3..18.

Type $83 additionally reserves b1 >= $F0 for run-length fills:

              b1 = $Fn, n != 0   ->  repeat b0, n+3 times          (2 bytes)
              b1 = $F0           ->  repeat b2, b0+19 times         (3 bytes)

The odd constants fall out of the on-cart implementation: it stores the first
byte itself and then lets one MVN block move (which transfers A+1 bytes from X
to X+1) propagate it, so the byte count is always the register value plus two.

Usage:  top_lzss.py <rom> <file-offset> [-o out.bin]
        top_lzss.py <rom> --scan            list every plausible block
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, SNES_ENV

STORED = 0
LZSS = 0x81
LZSS_RLE = 0x83


class BlockError(Exception):
    pass


def parse_header(d, off):
    if off + 9 > len(d):
        raise BlockError("truncated header")
    t = d[off]
    packed = int.from_bytes(d[off + 1:off + 5], "little")
    unpacked = int.from_bytes(d[off + 5:off + 9], "little")
    return t, packed, unpacked


def decode(d, off):
    """Decode the block at `off`; returns (type, packed_size, output bytes)."""
    t, packed, unpacked = parse_header(d, off)
    src = off + 9
    if t not in (LZSS, LZSS_RLE):
        # Stored: the +5 field is the byte count and the payload is raw.
        return t, unpacked, bytes(d[src:src + unpacked])

    end = src + packed
    out = bytearray()
    ctrl = 0
    bits = 0
    i = src
    while i < end:
        if bits == 0:
            if i >= len(d):
                raise BlockError("ran off the end of the image")
            ctrl = d[i]
            i += 1
            bits = 8
        flag = ctrl & 1
        ctrl >>= 1
        bits -= 1
        if flag:
            out.append(d[i])
            i += 1
            continue
        if i + 1 >= len(d):
            raise BlockError("truncated reference")
        b0, b1 = d[i], d[i + 1]
        if t == LZSS_RLE and b1 >= 0xF0:
            n = b1 & 0x0F
            if n:
                count = n + 3
                value = b0
                i += 2
            else:
                count = b0 + 19
                if i + 2 >= len(d):
                    raise BlockError("truncated long run")
                value = d[i + 2]
                i += 3
            out.extend(bytes([value]) * count)
            continue
        dist = b0 | ((b1 & 0x0F) << 8)
        length = (b1 >> 4) + 3
        if dist == 0 or dist > len(out):
            raise BlockError("bad distance %d at output %d" % (dist, len(out)))
        start = len(out) - dist
        for k in range(length):
            out.append(out[start + k])
        i += 2
    return t, packed, bytes(out)


def plausible(d, off):
    """Cheap filter used by --scan."""
    if off + 9 > len(d):
        return False
    t, packed, unpacked = parse_header(d, off)
    if t not in (LZSS, LZSS_RLE):
        return False
    if not (16 <= packed <= 0xFF00) or not (16 <= unpacked <= 0xFFFF):
        return False
    if unpacked < packed:                 # compression that expands is not used
        return False
    if off + 9 + packed > len(d):
        return False
    return True


def scan(d):
    hits = []
    for off in range(0, len(d) - 9):
        if not plausible(d, off):
            continue
        try:
            t, packed, out = decode(d, off)
        except BlockError:
            continue
        _, _, unpacked = parse_header(d, off)
        if len(out) != unpacked:
            continue
        hits.append((off, t, packed, unpacked))
    return hits


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    path = args[0] if args else rom_path(SNES_ENV)
    d = load(path)
    if "--scan" in sys.argv:
        hits = scan(d)
        print("# offset    type  packed   unpacked  ratio")
        for off, t, p, u in hits:
            print("0x%06X   $%02X  %7d  %8d   %.2fx" % (off, t, p, u, u / p))
        print("\n# %d blocks, %d packed bytes -> %d unpacked bytes"
              % (len(hits), sum(h[2] for h in hits), sum(h[3] for h in hits)))
        return
    off = int(args[1], 0)
    t, packed, out = decode(d, off)
    _, _, unpacked = parse_header(d, off)
    ok = "OK" if len(out) == unpacked else "MISMATCH"
    sys.stderr.write("type $%02X  packed %d  unpacked %d  produced %d  [%s]\n"
                     % (t, packed, unpacked, len(out), ok))
    dest = None
    if "-o" in sys.argv:
        dest = sys.argv[sys.argv.index("-o") + 1]
    if dest:
        with open(dest, "wb") as fh:
            fh.write(out)
    else:
        sys.stdout.buffer.write(out)


if __name__ == "__main__":
    main()
