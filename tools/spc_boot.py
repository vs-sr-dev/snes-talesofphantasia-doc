#!/usr/bin/env python3
"""Decode the SPC700 boot payload that Tales of Phantasia uploads at reset.

$00:F0F0 decompresses the block at $F3:BA66 into WRAM $7F:0000 and then hands
it to the IPL uploader at $00:F120.  The uploaded image is a plain list of

    u16 length
    u16 target address in APU RAM
    length bytes of data

repeated until a length of 0, whose address word is the entry point the IPL is
told to jump to.

Usage:  spc_boot.py <rom> [block-offset]     (default 0x33BA66)
        spc_boot.py <rom> [block-offset] --dump-dir DIR
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, SNES_ENV, entropy
from top_lzss import decode

DEFAULT_BLOCK = 0x33BA66


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else rom_path(SNES_ENV)
    off = int(args[1], 0) if len(args) > 1 else DEFAULT_BLOCK
    d = load(path)
    t, packed, img = decode(d, off)
    print("block 0x%06X : type $%02X, %d packed -> %d bytes" % (off, t, packed, len(img)))
    print()
    print("# idx  length  APU addr   entropy  note")
    i = 0
    idx = 0
    total = 0
    dump = None
    if "--dump-dir" in sys.argv:
        dump = sys.argv[sys.argv.index("--dump-dir") + 1]
        os.makedirs(dump, exist_ok=True)
    while i + 4 <= len(img):
        length = img[i] | (img[i + 1] << 8)
        addr = img[i + 2] | (img[i + 3] << 8)
        i += 4
        if length == 0:
            print("  --  %6s  $%04X      %7s  entry point, end of list" % ("-", addr, "-"))
            break
        chunk = img[i:i + length]
        i += length
        total += length
        note = ""
        if addr < 0x0100:
            note = "SPC700 zero page"
        elif addr >= 0xFF00:
            note = "overlaps the IPL ROM window"
        print("  %2d  %6d  $%04X-$%04X  %5.2f   %s"
              % (idx, length, addr, (addr + length - 1) & 0xFFFF, entropy(chunk), note))
        if dump:
            with open(os.path.join(dump, "spc_%02d_%04X.bin" % (idx, addr)), "wb") as fh:
                fh.write(chunk)
        idx += 1
    print("\n%d chunks, %d bytes of APU RAM written, %d bytes of the image consumed"
          % (idx, total, i))
    if i < len(img):
        print("%d trailing bytes not part of the transfer list" % (len(img) - i))


if __name__ == "__main__":
    main()
