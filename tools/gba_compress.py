#!/usr/bin/env python3
"""Survey the compression a GBA ROM uses.

Two questions are answered:

* does the code call the BIOS decompression services (SWI $11 LZ77UnCompWram,
  $12 LZ77UnCompVram, $13 HuffUnComp, $14/$15 RLUnComp, $16 Diff8bitUnFilter)?
* how many well-formed BIOS-format streams are actually present in the image,
  and how much of the ROM do they cover?

Usage:  gba_compress.py <rom> [--list]
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, GBA_ENV

SWI_NAMES = {0x11: "LZ77UnCompWram", 0x12: "LZ77UnCompVram", 0x13: "HuffUnComp",
             0x14: "RLUnCompWram", 0x15: "RLUnCompVram", 0x16: "Diff8bitUnFilterWram",
             0x17: "Diff8bitUnFilterVram", 0x18: "Diff16bitUnFilter",
             0x0B: "CpuSet", 0x0C: "CpuFastSet", 0x06: "Div", 0x08: "Sqrt",
             0x1F: "MidiKey2Freq", 0x00: "SoftReset", 0x04: "IntrWait",
             0x05: "VBlankIntrWait", 0x01: "RegisterRamReset"}


def count_swis(d):
    """Count Thumb (DF nn) and ARM (EF 00 00 nn) software interrupts."""
    thumb = {}
    arm = {}
    for i in range(0, len(d) - 1, 2):
        if d[i + 1] == 0xDF:
            thumb[d[i]] = thumb.get(d[i], 0) + 1
    for i in range(0, len(d) - 3, 4):
        if d[i + 3] == 0xEF and d[i + 2] == 0x00 and d[i + 1] == 0x00:
            arm[d[i]] = arm.get(d[i], 0) + 1
    return thumb, arm


def lz77_decode(d, off, limit=1 << 20):
    """BIOS LZ77 (types $10/$11).  Returns the decoded bytes or raises."""
    hdr = int.from_bytes(d[off:off + 4], "little")
    if (hdr & 0xFF) not in (0x10, 0x11):
        raise ValueError("not an LZ77 header")
    size = hdr >> 8
    if size == 0 or size > limit:
        raise ValueError("implausible size")
    out = bytearray()
    i = off + 4
    while len(out) < size:
        if i >= len(d):
            raise ValueError("truncated")
        flags = d[i]
        i += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if flags & (0x80 >> bit):
                if i + 1 >= len(d):
                    raise ValueError("truncated reference")
                b0, b1 = d[i], d[i + 1]
                i += 2
                length = (b0 >> 4) + 3
                dist = (((b0 & 0x0F) << 8) | b1) + 1
                if dist > len(out):
                    raise ValueError("bad distance")
                for _ in range(length):
                    out.append(out[len(out) - dist])
            else:
                out.append(d[i])
                i += 1
    return bytes(out), i - off


def scan_lz77(d, minsize=256):
    hits = []
    for off in range(0, len(d) - 4):
        if d[off] not in (0x10, 0x11):
            continue
        size = int.from_bytes(d[off:off + 4], "little") >> 8
        if size < minsize or size > (1 << 20):
            continue
        try:
            out, used = lz77_decode(d, off)
        except ValueError:
            continue
        if len(out) == size:
            hits.append((off, used, size))
    return hits


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else rom_path(GBA_ENV)
    d = load(path)
    thumb, arm = count_swis(d)
    print("# software-interrupt immediates found in the image")
    print("# (a coarse count: some are data that happens to look like an SWI)")
    print("  Thumb SWI:")
    for k in sorted(thumb, key=lambda x: -thumb[x])[:16]:
        print("    $%02X  %-22s %6d" % (k, SWI_NAMES.get(k, "?"), thumb[k]))
    print("  ARM SWI:")
    for k in sorted(arm, key=lambda x: -arm[x])[:8]:
        print("    $%02X  %-22s %6d" % (k, SWI_NAMES.get(k, "?"), arm[k]))
    print()
    hits = scan_lz77(d)
    packed = sum(h[1] for h in hits)
    unpacked = sum(h[2] for h in hits)
    print("# well-formed BIOS LZ77 streams (>= 256 bytes out): %d" % len(hits))
    print("# %d packed bytes -> %d unpacked bytes (%.1f%% of the image is LZ77 payload)"
          % (packed, unpacked, 100.0 * packed / len(d)))
    if "--list" in sys.argv:
        print("\n# offset    packed  unpacked  ratio")
        for off, used, size in hits:
            print("0x%06X  %7d  %8d  %.2fx" % (off, used, size, size / used))


if __name__ == "__main__":
    main()
