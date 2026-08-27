#!/usr/bin/env python3
"""Decode a GBA cartridge header, check its logo and complement, and report the
ARM entry chain plus any duplicate (multiboot) header.

Usage:  gba_header.py <rom>
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, GBA_ENV

LOGO_CRC_LEN = 156


def complement(d, base=0):
    chk = 0
    for b in d[base + 0xA0:base + 0xBD]:
        chk = (chk - b) & 0xFF
    return (chk - 0x19) & 0xFF


def branch_target(d, at):
    """Decode an ARM `b` at `at` and return the absolute address it jumps to."""
    word = int.from_bytes(d[at:at + 4], "little")
    if (word >> 24) & 0x0F != 0x0A:
        return None
    off = word & 0x00FFFFFF
    if off & 0x00800000:
        off -= 0x01000000
    return at + 8 + off * 4


def report(d, base, label):
    title = d[base + 0xA0:base + 0xAC].split(b"\x00")[0].decode("latin1")
    print("%s (offset 0x%02X)" % (label, base))
    print("  title           : %r" % title)
    print("  game code       : %r" % d[base + 0xAC:base + 0xB0].decode("latin1"))
    print("  maker code      : %r" % d[base + 0xB0:base + 0xB2].decode("latin1"))
    print("  fixed byte      : $%02X %s" % (d[base + 0xB2],
                                            "(correct)" if d[base + 0xB2] == 0x96 else "(WRONG)"))
    print("  unit / device   : $%02X / $%02X" % (d[base + 0xB3], d[base + 0xB4]))
    print("  software version: $%02X" % d[base + 0xBC])
    stored = d[base + 0xBD]
    calc = complement(d, base)
    print("  header checksum : $%02X (computed $%02X) %s"
          % (stored, calc, "OK" if stored == calc else "MISMATCH"))
    tgt = branch_target(d, base)
    print("  entry branch    : 0x%08X" % tgt if tgt is not None else "  entry branch    : not a branch")
    print()


def main():
    path = rom_path(GBA_ENV)
    d = load(path)
    print("file : %s" % path)
    print("size : %d bytes (%d Mbit)\n" % (len(d), len(d) * 8 // (1024 * 1024)))
    logo = d[0x04:0x04 + LOGO_CRC_LEN]
    print("Nintendo logo    : %d bytes, sha1 %s" % (len(logo), __import__("hashlib").sha1(logo).hexdigest()))
    dup = d[0x00:0xC0] == d[0xC0:0x180]
    print("header duplicated at 0xC0: %s\n" % ("yes (multiboot layout)" if dup else "no"))
    report(d, 0x00, "cartridge header")
    if dup:
        report(d, 0xC0, "duplicate header")
    print("first words after the header block:")
    for off in range(0x180, 0x1C0, 4):
        print("  0x%03X  %08X" % (off, int.from_bytes(d[off:off + 4], "little")))


if __name__ == "__main__":
    main()
