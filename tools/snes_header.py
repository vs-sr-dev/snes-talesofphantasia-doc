#!/usr/bin/env python3
"""Decode the SNES cartridge header(s) of a ROM and verify the checksum.

Tales of Phantasia is one of only two commercial ExHiROM titles, so the tool
prints every candidate header slot rather than guessing one.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, SNES_ENV, hexdump

SLOTS = [("LoROM", 0x007FB0), ("HiROM", 0x00FFB0), ("ExHiROM", 0x40FFB0)]

MAP_MODE = {
    0x20: "LoROM", 0x21: "HiROM", 0x22: "LoROM+S-DD1", 0x23: "SA-1",
    0x25: "ExHiROM", 0x30: "LoROM+FastROM", 0x31: "HiROM+FastROM",
    0x32: "ExLoROM+FastROM", 0x35: "ExHiROM+FastROM",
}

CHIPSET = {
    0x00: "ROM only", 0x01: "ROM + RAM", 0x02: "ROM + RAM + battery",
    0x03: "ROM + coprocessor", 0x04: "ROM + coprocessor + RAM",
    0x05: "ROM + coprocessor + RAM + battery",
}

REGION = {0x00: "Japan (NTSC)", 0x01: "USA/Canada (NTSC)", 0x02: "Europe/Oceania/Asia (PAL)"}

VECTORS_N = ["--", "--", "COP", "BRK", "ABORT", "NMI", "RESET", "IRQ"]
VECTORS_E = ["--", "--", "COP", "--", "ABORT", "NMI", "RESET", "IRQ/BRK"]


def u16(d, o):
    return d[o] | (d[o + 1] << 8)


def score(d, base):
    """Cheap plausibility score for a header slot."""
    if base + 0x50 > len(d):
        return -1
    title = d[base + 0x10:base + 0x25]
    printable = sum(1 for c in title if 0x20 <= c < 0x7F)
    chk = u16(d, base + 0x2E)
    cmp_ = u16(d, base + 0x2C)
    return printable + (16 if (chk ^ cmp_) == 0xFFFF else 0)


def report(d, base, label):
    print("=" * 72)
    print("header slot: %-8s  file offset 0x%06X" % (label, base))
    print("=" * 72)
    maker = d[base:base + 2].decode("latin1")
    game = d[base + 2:base + 6].decode("latin1")
    title = d[base + 0x10:base + 0x25].decode("shift_jis", "replace")
    mm = d[base + 0x25]
    print("  maker code (ext)  : %r" % maker)
    print("  game code  (ext)  : %r" % game)
    print("  title             : %r" % title)
    print("  map mode   $%02X    : %s" % (mm, MAP_MODE.get(mm, "?")))
    print("  chipset    $%02X    : %s" % (d[base + 0x26], CHIPSET.get(d[base + 0x26], "?")))
    rs = d[base + 0x27]
    print("  ROM size   $%02X    : %d KiB nominal (%d Mbit)" % (rs, 1 << rs, (1 << rs) // 128))
    ss = d[base + 0x28]
    print("  SRAM size  $%02X    : %s" % (ss, ("%d KiB" % (1 << ss)) if ss else "none"))
    print("  region     $%02X    : %s" % (d[base + 0x29], REGION.get(d[base + 0x29], "?")))
    print("  dev id     $%02X    : %s" % (d[base + 0x2A],
          "see extended header" if d[base + 0x2A] == 0x33 else "legacy"))
    print("  version    $%02X    : 1.%d" % (d[base + 0x2B], d[base + 0x2B]))
    chk, cmp_ = u16(d, base + 0x2E), u16(d, base + 0x2C)
    print("  checksum          : $%04X   complement $%04X   %s"
          % (chk, cmp_, "consistent" if (chk ^ cmp_) == 0xFFFF else "INCONSISTENT"))
    print("  vectors (native)  : " + "  ".join(
        "%s=$%04X" % (VECTORS_N[i], u16(d, base + 0x30 + i * 2))
        for i in range(8) if VECTORS_N[i] != "--"))
    print("  vectors (emul.)   : " + "  ".join(
        "%s=$%04X" % (VECTORS_E[i], u16(d, base + 0x40 + i * 2))
        for i in range(8) if VECTORS_E[i] != "--"))
    print()


def sum16(d):
    """SNES checksum: byte sum mod 65536, with short ROMs mirrored to a power of two."""
    n = len(d)
    p = 1 << (n.bit_length() - 1)
    if p == n:
        return sum(d) & 0xFFFF
    rest = d[p:]
    mirror = len(rest)
    reps = p // mirror if mirror else 0
    return (sum(d[:p]) + sum(rest) * reps) & 0xFFFF


def main():
    path = rom_path(SNES_ENV)
    d = load(path)
    print("file   : %s" % path)
    print("size   : %d bytes (%d Mbit)\n" % (len(d), len(d) * 8 // (1024 * 1024)))
    best = max(SLOTS, key=lambda s: score(d, s[1]))
    for label, base in SLOTS:
        if score(d, base) >= 24:
            report(d, base, label + (" <- best match" if (label, base) == best else ""))
    s = sum16(d)
    print("computed checksum over the whole image: $%04X (complement $%04X)" % (s, s ^ 0xFFFF))


if __name__ == "__main__":
    main()
