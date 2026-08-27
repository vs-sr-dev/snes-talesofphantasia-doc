#!/usr/bin/env python3
"""Recover the resource list of Tales of Phantasia (SNES) from its call sites.

The game has no central file table: every asset is fetched by a literal
(bank, offset) pair immediately before a `JSL $C7F4CF` into the block decoder.
The idiom the compiler emits is

        LDX #dest_offset          ; A2 lo hi     (optional)
        LDA #dest_bank            ; A9 bb
        PHA / PLB                 ; 48 AB
        LDY #source_offset        ; A0 lo hi
        LDA #source_bank          ; A9 ss
        JSL $C7F4CF               ; 22 CF F4 C7

so the two immediates in front of the JSL are enough to name the block.  The
tool then decodes each block to confirm it really is one.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, SNES_ENV
from top_lzss import parse_header, decode, BlockError

JSL_DECOMP = bytes.fromhex("22cff4c7")


def snes_to_file(bank, off):
    """ExHiROM: banks $C0-$FF address the first 4 MB of the image linearly."""
    if 0xC0 <= bank <= 0xFF:
        return ((bank - 0xC0) << 16) | off
    if 0x40 <= bank <= 0x7D:
        return 0x400000 | ((bank - 0x40) << 16) | off
    return None


def file_to_snes(off):
    if off < 0x400000:
        return 0xC0 + (off >> 16), off & 0xFFFF
    return 0x40 + ((off - 0x400000) >> 16), off & 0xFFFF


def main():
    path = rom_path(SNES_ENV)
    d = load(path)
    i = 0
    seen = {}
    rows = []
    while True:
        j = d.find(JSL_DECOMP, i)
        if j < 0:
            break
        i = j + 1
        if j < 5:
            continue
        # LDY #imm16 ; LDA #imm8 ; JSL
        if d[j - 5] != 0xA0 or d[j - 2] != 0xA9:
            rows.append((j, None, None, "call site does not use literal operands"))
            continue
        src_off = d[j - 4] | (d[j - 3] << 8)
        src_bank = d[j - 1]
        fo = snes_to_file(src_bank, src_off)
        note = ""
        if fo is None or fo >= len(d):
            note = "source outside the image"
        else:
            try:
                t, packed, unpacked = parse_header(d, fo)
                tt, _, out = decode(d, fo)
                note = ("type $%02X  %d -> %d bytes%s"
                        % (t, packed, unpacked,
                           "" if len(out) == unpacked else "  [SIZE MISMATCH]"))
            except BlockError as e:
                note = "not a block (%s)" % e
        rows.append((j, src_bank, src_off, note))
        if fo is not None:
            seen.setdefault(fo, []).append(j)

    print("# call sites into the block decoder $C7:F4CF")
    print("# callsite            source            block")
    for j, bank, off, note in rows:
        cb, co = file_to_snes(j)
        if bank is None:
            print("0x%06X ($%02X:%04X)  %-17s %s" % (j, cb, co, "-", note))
        else:
            fo = snes_to_file(bank, off)
            print("0x%06X ($%02X:%04X)  $%02X:%04X = 0x%06X  %s"
                  % (j, cb, co, bank, off, fo if fo is not None else 0, note))
    ok = [r for r in rows if r[1] is not None and r[3].startswith("type")]
    print("\n# %d call sites, %d resolved to a valid block, %d distinct blocks"
          % (len(rows), len(ok), len(seen)))


if __name__ == "__main__":
    main()
