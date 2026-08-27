# 09 — The GBA cartridge

Report: [`reports/gba-header.txt`](../reports/gba-header.txt)
Tool: [`tools/gba_header.py`](../tools/gba_header.py)

## The header, twice

```
title            : 'PHANTASIA'
game code        : 'AN8J'
maker code       : 'AF'          (Namco, same as the 1995 cartridge)
fixed byte       : $96           correct
software version : $00
header checksum  : $20           computed $20, OK
```

The Nintendo logo occupies its usual 156 bytes at `+$04` and matches the
required data, as it must for the boot ROM to run the cartridge at all.

The interesting part is what happens next. **The complete 192-byte header is
present twice**, at `0x00` and at `0xC0`, byte for byte. The two entry
branches chain:

```
0x0000   b 0x00C0        cartridge entry -> the second header
0x00C0   b 0x0180        second entry    -> the real crt0
0x0180   crt0 begins
```

That is the layout Nintendo's SDK emits for a build that also supports
**multiboot** — the second header is the one a multiboot image needs at its
start, so a single object can be burned to mask ROM or sent over the link
cable. Whether the shipped game ever used it is another question; what the
image records is that the build was configured for it.

## crt0

```
0x0180  mov  r0, #0x12          ; IRQ mode
0x0184  msr  cpsr_fc, r0
0x0188  ldr  sp, [pc, #0x28]    ; -> 0x03007FA0
0x018C  mov  r0, #0x1F          ; System mode
0x0190  msr  cpsr_fc, r0
0x0194  ldr  sp, [pc, #0x18]    ; -> 0x03007E00
0x0198  ldr  r1, [pc, #0x174]
0x019C  add  r0, pc, #0x18
0x01A0  str  r0, [r1]           ; install the IRQ handler pointer
0x01A4  ldr  r1, [pc, #0x16C]
0x01A8  mov  lr, pc
0x01AC  bx   r1                 ; -> main
0x01B0  b    0x0180             ; if main ever returns, reboot
```

Textbook ARM7 start-up: two stacks, an IRQ vector installed at the top of
IWRAM, then an interworking call into the game. Nothing bespoke.

## Region map

Produced with `TOP_BLOCK=0x10000 python tools/rom_map.py <rom>` →
[`reports/gba-rom-map.txt`](../reports/gba-rom-map.txt), refined by the
compression and audio scans.

| Span | Content |
|---|---|
| `0x000000-0x00017F` | the two cartridge headers |
| `0x000180-0x0BFFFF` | ARM and Thumb code |
| `0x0C0078`, `0x0C0678` | M4A voicegroups (instrument tables) |
| `0x0C0ED8-0x0C1357` | M4A song table, 144 entries |
| `0x0C2000-0x25FFFF` | 8-bit signed PCM instrument samples |
| `0x260000-0x7C0000` | LZ77 / RLE packed assets |
| `~0x5CA000-0x5D0000` | a cluster of asset pointer directories |
| `0x7F3985-0x7FFFFF` | 49.6 KiB of `$00` |

## Space

Unlike its ancestor, this cartridge is not full.

```
$00 runs of 256 bytes or more : 121 runs, 344,488 bytes
trailing filler               : 50,811 bytes (49.6 KiB)
```

344 KiB of `$00` in long runs, on a 64 Mbit part. The 1995 cartridge managed
2,380 bytes of filler on a 48 Mbit part
([08](08-snes-leftovers.md)). Whatever else changed between the two builds, the
pressure on cartridge space plainly did not survive the transition.

## No strings here either

The GBA image contains no filenames, no build stamps and no debug text. Every
printable run that looks like a word is Thumb opcode soup. The single most
common one, `WFNFEF`, occurs 435 times and is just a run of `$46xx`
halfwords — Thumb high-register `MOV` — read as ASCII. Both generations of this
game shipped without any toolchain fingerprints.
