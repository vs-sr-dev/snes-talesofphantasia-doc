#!/usr/bin/env python3
"""A small 65816 disassembler, good enough to read SNES boot and engine code.

Usage:  dis65816.py <rom> <file-offset> [count] [--m8|--m16] [--x8|--x16]
                    [--pc=XXXX] [--bank=XX]

M/X operand sizes are tracked through SEP/REP as the listing is produced, which
is enough for straight-line boot and engine code.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import load

IMP, IMM_M, IMM_X, IMM8, DP, DPX, DPY, IDP, IDPX, IDPY, IDL, IDLY, ABS, ABX, ABY, \
    ABL, ALX, IND, IAX, IAL, SR, SRY, BLK, REL, RELL, ACC = range(26)

OPS = {}
for code, mnem, mode in [
 (0x00, "BRK", IMM8), (0x01, "ORA", IDPX), (0x02, "COP", IMM8), (0x03, "ORA", SR),
 (0x04, "TSB", DP), (0x05, "ORA", DP), (0x06, "ASL", DP), (0x07, "ORA", IDL),
 (0x08, "PHP", IMP), (0x09, "ORA", IMM_M), (0x0A, "ASL", ACC), (0x0B, "PHD", IMP),
 (0x0C, "TSB", ABS), (0x0D, "ORA", ABS), (0x0E, "ASL", ABS), (0x0F, "ORA", ABL),
 (0x10, "BPL", REL), (0x11, "ORA", IDPY), (0x12, "ORA", IDP), (0x13, "ORA", SRY),
 (0x14, "TRB", DP), (0x15, "ORA", DPX), (0x16, "ASL", DPX), (0x17, "ORA", IDLY),
 (0x18, "CLC", IMP), (0x19, "ORA", ABY), (0x1A, "INC", ACC), (0x1B, "TCS", IMP),
 (0x1C, "TRB", ABS), (0x1D, "ORA", ABX), (0x1E, "ASL", ABX), (0x1F, "ORA", ALX),
 (0x20, "JSR", ABS), (0x21, "AND", IDPX), (0x22, "JSL", ABL), (0x23, "AND", SR),
 (0x24, "BIT", DP), (0x25, "AND", DP), (0x26, "ROL", DP), (0x27, "AND", IDL),
 (0x28, "PLP", IMP), (0x29, "AND", IMM_M), (0x2A, "ROL", ACC), (0x2B, "PLD", IMP),
 (0x2C, "BIT", ABS), (0x2D, "AND", ABS), (0x2E, "ROL", ABS), (0x2F, "AND", ABL),
 (0x30, "BMI", REL), (0x31, "AND", IDPY), (0x32, "AND", IDP), (0x33, "AND", SRY),
 (0x34, "BIT", DPX), (0x35, "AND", DPX), (0x36, "ROL", DPX), (0x37, "AND", IDLY),
 (0x38, "SEC", IMP), (0x39, "AND", ABY), (0x3A, "DEC", ACC), (0x3B, "TSC", IMP),
 (0x3C, "BIT", ABX), (0x3D, "AND", ABX), (0x3E, "ROL", ABX), (0x3F, "AND", ALX),
 (0x40, "RTI", IMP), (0x41, "EOR", IDPX), (0x42, "WDM", IMM8), (0x43, "EOR", SR),
 (0x44, "MVP", BLK), (0x45, "EOR", DP), (0x46, "LSR", DP), (0x47, "EOR", IDL),
 (0x48, "PHA", IMP), (0x49, "EOR", IMM_M), (0x4A, "LSR", ACC), (0x4B, "PHK", IMP),
 (0x4C, "JMP", ABS), (0x4D, "EOR", ABS), (0x4E, "LSR", ABS), (0x4F, "EOR", ABL),
 (0x50, "BVC", REL), (0x51, "EOR", IDPY), (0x52, "EOR", IDP), (0x53, "EOR", SRY),
 (0x54, "MVN", BLK), (0x55, "EOR", DPX), (0x56, "LSR", DPX), (0x57, "EOR", IDLY),
 (0x58, "CLI", IMP), (0x59, "EOR", ABY), (0x5A, "PHY", IMP), (0x5B, "TCD", IMP),
 (0x5C, "JML", ABL), (0x5D, "EOR", ABX), (0x5E, "LSR", ABX), (0x5F, "EOR", ALX),
 (0x60, "RTS", IMP), (0x61, "ADC", IDPX), (0x62, "PER", RELL), (0x63, "ADC", SR),
 (0x64, "STZ", DP), (0x65, "ADC", DP), (0x66, "ROR", DP), (0x67, "ADC", IDL),
 (0x68, "PLA", IMP), (0x69, "ADC", IMM_M), (0x6A, "ROR", ACC), (0x6B, "RTL", IMP),
 (0x6C, "JMP", IND), (0x6D, "ADC", ABS), (0x6E, "ROR", ABS), (0x6F, "ADC", ABL),
 (0x70, "BVS", REL), (0x71, "ADC", IDPY), (0x72, "ADC", IDP), (0x73, "ADC", SRY),
 (0x74, "STZ", DPX), (0x75, "ADC", DPX), (0x76, "ROR", DPX), (0x77, "ADC", IDLY),
 (0x78, "SEI", IMP), (0x79, "ADC", ABY), (0x7A, "PLY", IMP), (0x7B, "TDC", IMP),
 (0x7C, "JMP", IAX), (0x7D, "ADC", ABX), (0x7E, "ROR", ABX), (0x7F, "ADC", ALX),
 (0x80, "BRA", REL), (0x81, "STA", IDPX), (0x82, "BRL", RELL), (0x83, "STA", SR),
 (0x84, "STY", DP), (0x85, "STA", DP), (0x86, "STX", DP), (0x87, "STA", IDL),
 (0x88, "DEY", IMP), (0x89, "BIT", IMM_M), (0x8A, "TXA", IMP), (0x8B, "PHB", IMP),
 (0x8C, "STY", ABS), (0x8D, "STA", ABS), (0x8E, "STX", ABS), (0x8F, "STA", ABL),
 (0x90, "BCC", REL), (0x91, "STA", IDPY), (0x92, "STA", IDP), (0x93, "STA", SRY),
 (0x94, "STY", DPX), (0x95, "STA", DPX), (0x96, "STX", DPY), (0x97, "STA", IDLY),
 (0x98, "TYA", IMP), (0x99, "STA", ABY), (0x9A, "TXS", IMP), (0x9B, "TXY", IMP),
 (0x9C, "STZ", ABS), (0x9D, "STA", ABX), (0x9E, "STZ", ABX), (0x9F, "STA", ALX),
 (0xA0, "LDY", IMM_X), (0xA1, "LDA", IDPX), (0xA2, "LDX", IMM_X), (0xA3, "LDA", SR),
 (0xA4, "LDY", DP), (0xA5, "LDA", DP), (0xA6, "LDX", DP), (0xA7, "LDA", IDL),
 (0xA8, "TAY", IMP), (0xA9, "LDA", IMM_M), (0xAA, "TAX", IMP), (0xAB, "PLB", IMP),
 (0xAC, "LDY", ABS), (0xAD, "LDA", ABS), (0xAE, "LDX", ABS), (0xAF, "LDA", ABL),
 (0xB0, "BCS", REL), (0xB1, "LDA", IDPY), (0xB2, "LDA", IDP), (0xB3, "LDA", SRY),
 (0xB4, "LDY", DPX), (0xB5, "LDA", DPX), (0xB6, "LDX", DPY), (0xB7, "LDA", IDLY),
 (0xB8, "CLV", IMP), (0xB9, "LDA", ABY), (0xBA, "TSX", IMP), (0xBB, "TYX", IMP),
 (0xBC, "LDY", ABX), (0xBD, "LDA", ABX), (0xBE, "LDX", ABY), (0xBF, "LDA", ALX),
 (0xC0, "CPY", IMM_X), (0xC1, "CMP", IDPX), (0xC2, "REP", IMM8), (0xC3, "CMP", SR),
 (0xC4, "CPY", DP), (0xC5, "CMP", DP), (0xC6, "DEC", DP), (0xC7, "CMP", IDL),
 (0xC8, "INY", IMP), (0xC9, "CMP", IMM_M), (0xCA, "DEX", IMP), (0xCB, "WAI", IMP),
 (0xCC, "CPY", ABS), (0xCD, "CMP", ABS), (0xCE, "DEC", ABS), (0xCF, "CMP", ABL),
 (0xD0, "BNE", REL), (0xD1, "CMP", IDPY), (0xD2, "CMP", IDP), (0xD3, "CMP", SRY),
 (0xD4, "PEI", DP), (0xD5, "CMP", DPX), (0xD6, "DEC", DPX), (0xD7, "CMP", IDLY),
 (0xD8, "CLD", IMP), (0xD9, "CMP", ABY), (0xDA, "PHX", IMP), (0xDB, "STP", IMP),
 (0xDC, "JML", IAL), (0xDD, "CMP", ABX), (0xDE, "DEC", ABX), (0xDF, "CMP", ALX),
 (0xE0, "CPX", IMM_X), (0xE1, "SBC", IDPX), (0xE2, "SEP", IMM8), (0xE3, "SBC", SR),
 (0xE4, "CPX", DP), (0xE5, "SBC", DP), (0xE6, "INC", DP), (0xE7, "SBC", IDL),
 (0xE8, "INX", IMP), (0xE9, "SBC", IMM_M), (0xEA, "NOP", IMP), (0xEB, "XBA", IMP),
 (0xEC, "CPX", ABS), (0xED, "SBC", ABS), (0xEE, "INC", ABS), (0xEF, "SBC", ABL),
 (0xF0, "BEQ", REL), (0xF1, "SBC", IDPY), (0xF2, "SBC", IDP), (0xF3, "SBC", SRY),
 (0xF4, "PEA", ABS), (0xF5, "SBC", DPX), (0xF6, "INC", DPX), (0xF7, "SBC", IDLY),
 (0xF8, "SED", IMP), (0xF9, "SBC", ABY), (0xFA, "PLX", IMP), (0xFB, "XCE", IMP),
 (0xFC, "JSR", IAX), (0xFD, "SBC", ABX), (0xFE, "INC", ABX), (0xFF, "SBC", ALX)]:
    OPS[code] = (mnem, mode)

SIZES = {IMP: 1, ACC: 1, IMM8: 2, DP: 2, DPX: 2, DPY: 2, IDP: 2, IDPX: 2, IDPY: 2,
         IDL: 2, IDLY: 2, SR: 2, SRY: 2, REL: 2, ABS: 3, ABX: 3, ABY: 3, IND: 3,
         IAX: 3, IAL: 3, RELL: 3, BLK: 3, ABL: 4, ALX: 4}

MMIO = {
 0x2100: "INIDISP", 0x2101: "OBSEL", 0x2102: "OAMADDL", 0x2103: "OAMADDH",
 0x2104: "OAMDATA", 0x2105: "BGMODE", 0x2106: "MOSAIC", 0x2107: "BG1SC",
 0x2108: "BG2SC", 0x2109: "BG3SC", 0x210A: "BG4SC", 0x210B: "BG12NBA",
 0x210C: "BG34NBA", 0x210D: "BG1HOFS", 0x210E: "BG1VOFS", 0x2115: "VMAIN",
 0x2116: "VMADDL", 0x2117: "VMADDH", 0x2118: "VMDATAL", 0x2119: "VMDATAH",
 0x211A: "M7SEL", 0x211B: "M7A", 0x2121: "CGADD", 0x2122: "CGDATA",
 0x2123: "W12SEL", 0x2126: "WH0", 0x212C: "TM", 0x212D: "TS", 0x212E: "TMW",
 0x212F: "TSW", 0x2130: "CGWSEL", 0x2131: "CGADSUB", 0x2132: "COLDATA",
 0x2133: "SETINI", 0x2134: "MPYL", 0x2137: "SLHV", 0x2139: "VMDATALREAD",
 0x213A: "VMDATAHREAD", 0x213C: "OPHCT", 0x213D: "OPVCT", 0x213E: "STAT77",
 0x213F: "STAT78", 0x2140: "APUIO0", 0x2141: "APUIO1", 0x2142: "APUIO2",
 0x2143: "APUIO3", 0x2180: "WMDATA", 0x2181: "WMADDL", 0x2182: "WMADDM",
 0x2183: "WMADDH", 0x4016: "JOYSER0", 0x4017: "JOYSER1", 0x4200: "NMITIMEN",
 0x4201: "WRIO", 0x4202: "WRMPYA", 0x4203: "WRMPYB", 0x4204: "WRDIVL",
 0x4205: "WRDIVH", 0x4206: "WRDIVB", 0x4207: "HTIMEL", 0x4209: "VTIMEL",
 0x420B: "MDMAEN", 0x420C: "HDMAEN", 0x420D: "MEMSEL", 0x4210: "RDNMI",
 0x4211: "TIMEUP", 0x4212: "HVBJOY", 0x4214: "RDDIVL", 0x4216: "RDMPYL",
 0x4218: "JOY1L", 0x4219: "JOY1H", 0x421A: "JOY2L", 0x421B: "JOY2H",
 0x4300: "DMAP0", 0x4301: "BBAD0", 0x4302: "A1T0L", 0x4303: "A1T0H",
 0x4304: "A1B0", 0x4305: "DAS0L", 0x4306: "DAS0H", 0x4307: "DASB0",
 0x4310: "DMAP1", 0x4311: "BBAD1", 0x4312: "A1T1L", 0x4314: "A1B1",
 0x4315: "DAS1L", 0x4320: "DMAP2", 0x4321: "BBAD2", 0x4322: "A1T2L",
}


def note(addr):
    a = addr & 0xFFFF
    n = MMIO.get(a)
    return "  ; %s" % n if n and 0x2100 <= a <= 0x43FF else ""


def disasm(d, off, count, pc=None, m8=True, x8=True, bank=None):
    out = []
    i = off
    for _ in range(count):
        if i >= len(d):
            break
        op = d[i]
        mnem, mode = OPS[op]
        if mode == IMM_M:
            n = 2 if m8 else 3
        elif mode == IMM_X:
            n = 2 if x8 else 3
        else:
            n = SIZES[mode]
        raw = d[i:i + n]
        a = (pc if pc is not None else i) + (i - off)
        ops = raw[1:]
        v = int.from_bytes(ops, "little")
        if mode == IMP:
            txt = mnem
        elif mode == ACC:
            txt = "%s A" % mnem
        elif mode in (IMM_M, IMM_X, IMM8):
            txt = "%s #$%0*X" % (mnem, len(ops) * 2, v)
        elif mode == DP:
            txt = "%s $%02X" % (mnem, v)
        elif mode == DPX:
            txt = "%s $%02X,X" % (mnem, v)
        elif mode == DPY:
            txt = "%s $%02X,Y" % (mnem, v)
        elif mode == IDP:
            txt = "%s ($%02X)" % (mnem, v)
        elif mode == IDPX:
            txt = "%s ($%02X,X)" % (mnem, v)
        elif mode == IDPY:
            txt = "%s ($%02X),Y" % (mnem, v)
        elif mode == IDL:
            txt = "%s [$%02X]" % (mnem, v)
        elif mode == IDLY:
            txt = "%s [$%02X],Y" % (mnem, v)
        elif mode == SR:
            txt = "%s $%02X,S" % (mnem, v)
        elif mode == SRY:
            txt = "%s ($%02X,S),Y" % (mnem, v)
        elif mode == ABS:
            txt = "%s $%04X%s" % (mnem, v, note(v))
        elif mode == ABX:
            txt = "%s $%04X,X%s" % (mnem, v, note(v))
        elif mode == ABY:
            txt = "%s $%04X,Y%s" % (mnem, v, note(v))
        elif mode == ABL:
            txt = "%s $%06X" % (mnem, v)
        elif mode == ALX:
            txt = "%s $%06X,X" % (mnem, v)
        elif mode == IND:
            txt = "%s ($%04X)" % (mnem, v)
        elif mode == IAX:
            txt = "%s ($%04X,X)" % (mnem, v)
        elif mode == IAL:
            txt = "%s [$%04X]" % (mnem, v)
        elif mode == BLK:
            txt = "%s $%02X,$%02X" % (mnem, ops[1], ops[0])
        elif mode == REL:
            d8 = ops[0] - 256 if ops[0] > 127 else ops[0]
            txt = "%s $%04X" % (mnem, (a + 2 + d8) & 0xFFFF)
        elif mode == RELL:
            d16 = v - 65536 if v > 32767 else v
            txt = "%s $%04X" % (mnem, (a + 3 + d16) & 0xFFFF)
        else:
            txt = mnem
        prefix = "%02X:" % bank if bank is not None else ""
        out.append("%s%04X  %-12s %s" % (prefix, a & 0xFFFF, raw.hex(" "), txt))
        if mnem == "SEP":
            m8 = m8 or bool(ops[0] & 0x20)
            x8 = x8 or bool(ops[0] & 0x10)
        elif mnem == "REP":
            m8 = m8 and not (ops[0] & 0x20)
            x8 = x8 and not (ops[0] & 0x10)
        i += n
    return "\n".join(out), i


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    flags = [x for x in sys.argv[1:] if x.startswith("--")]
    if len(a) < 2:
        sys.exit("usage: dis65816.py <rom> <offset> [count] [--m16] [--x16] "
                 "[--pc=XXXX] [--bank=XX]")
    d = load(a[0])
    off = int(a[1], 0)
    count = int(a[2], 0) if len(a) > 2 else 64
    m8 = "--m16" not in flags
    x8 = "--x16" not in flags
    pc = bank = None
    for f in flags:
        if f.startswith("--pc="):
            pc = int(f[5:].lstrip("$"), 16)
        if f.startswith("--bank="):
            bank = int(f[7:].lstrip("$"), 16)
    print(disasm(d, off, count, pc, m8, x8, bank)[0])


if __name__ == "__main__":
    main()
