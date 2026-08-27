# 02 — The SNES cartridge: ExHiROM, and a header written twice

Reproduce with: `python tools/snes_header.py <rom>` → [`reports/snes-header.txt`](../reports/snes-header.txt)

## The header

*Tales of Phantasia* is one of only two commercially released games that use
the Super Famicom's **ExHiROM** mapping (`$25`, or `$35` with FastROM timing);
the other is *Dai Kaijuu Monogatari II*. The mode exists because the ordinary
HiROM address space tops out at 32 Mbit and this cartridge is 48.

Decoded fields, identical in both header slots except where noted:

| Offset in slot | Field | Value |
|---|---|---|
| `+$00` | extended maker code | `AF` (Namco) |
| `+$02` | extended game code | `ATVJ` |
| `+$10` | title, 21 bytes | `TALES OF PHANTASIA   ` |
| `+$25` | map mode | `$35` — **ExHiROM + FastROM** |
| `+$26` | chipset | `$02` — ROM + RAM + battery, **no coprocessor** |
| `+$27` | ROM size | `$0D` — 8192 KiB nominal (the part is 6 MiB) |
| `+$28` | SRAM size | `$03` — 8 KiB |
| `+$29` | region | `$00` — Japan, NTSC |
| `+$2A` | developer id | `$33` — "look in the extended header" |
| `+$2B` | version | `$00` — 1.0 |
| `+$2C/$2E` | checksum complement / checksum | see below |

Worth stating plainly because it is often assumed otherwise: **there is no
enhancement chip.** No SA-1, no S-DD1, no SuperFX. The 48-megabit part is
plain mask ROM in ExHiROM mode, and every trick in the rest of this repository
is done by the 5A22 and the SPC700 alone.

## Two headers, one of them a stub

The image carries the header twice:

```
0x00FFB0   maker AF, game ATVJ, title TALES OF PHANTASIA, map $35,
           checksum $0000, complement $FFFF        <- placeholder
0x40FFB0   maker AF, game ATVJ, title TALES OF PHANTASIA, map $35,
           checksum $7C57, complement $83A8        <- the real one
```

`$7C57` is the correct sum for this image: adding every byte of the 6 MiB file
modulo 65536 gives exactly `$7C57`, and `$7C57 ^ $83A8 == $FFFF`.

The copy at `0x00FFB0` was never filled in. Its checksum field is the
untouched `$0000 / $FFFF` a build tool leaves before the checksum pass runs,
which tells us the pass wrote only the ExHiROM slot.

## The boot page is duplicated too

The stub header is not an accident of the tooling — it is the tail of a
deliberate 4 KiB duplication. Comparing `0x000000-0x00FFFF` with
`0x400000-0x40FFFF` byte by byte:

```
identical  $F000-$FFDB  (4060 bytes)
identical  $FFE0-$FFFF  (32 bytes)
```

Everything below `$F000` differs; everything from `$F000` up matches except the
four checksum bytes at `$FFDC-$FFDF`. In other words the **entire boot page —
reset code, APU uploader, header text and all six vector pairs — exists twice
in the cartridge**, once at ROM `0x00F000` and once at ROM `0x40F000`, so that
the same code runs whichever of the two ExHiROM windows the CPU is looking
through. That is the mapping's whole difficulty solved in 4 KiB of mask ROM.

## The memory map, as the code confirms it

ExHiROM splits the cartridge into a lower and an upper window:

| CPU banks | ROM offset |
|---|---|
| `$C0-$FF` `$0000-$FFFF` | `0x000000` + (bank − `$C0`) × `$10000` |
| `$80-$BF` `$8000-$FFFF` | mirrors of the same first 4 MiB |
| `$40-$7D` `$0000-$FFFF` | `0x400000` + (bank − `$40`) × `$10000` |
| `$00-$3F` `$8000-$FFFF` | mirrors of the extension |

Two independent pieces of evidence pin this down rather than assuming it:

1. **The reset vector.** At power-on the CPU is in bank `$00`, so it fetches
   `$00:FFFC` — which lands in the *extension*, at ROM `0x40FFFC`. That is
   precisely the slot whose checksum is real. The stub at `0x00FFB0` is the
   copy the hardware never reads at reset.
2. **The first far jump.** The reset routine ends with `JML $C0BF73`
   ([03](03-snes-boot.md)), and ROM `0x00BF73` does contain a sensible
   second-stage boot routine, while `0x40BF73` does not. Banks `$C0+`
   therefore address the first 4 MiB.

Throughout this repository the conversion used is

```python
def snes_to_file(bank, off):
    if 0xC0 <= bank <= 0xFF: return ((bank - 0xC0) << 16) | off
    if 0x40 <= bank <= 0x7D: return 0x400000 | ((bank - 0x40) << 16) | off
```

which is the mapping [`tools/res_calls.py`](../tools/res_calls.py) uses to turn
94 literal operands in the code into 94 valid packed blocks — a fairly strong
consistency check on the whole model.

## Vectors

Both slots carry the same table. `$F000` is unused; the game uses NMI, IRQ and
a shared trap for COP/BRK/ABORT.

| Vector | Native | Emulation |
|---|---|---|
| COP | `$F002` | `$F002` |
| BRK | `$F002` | — |
| ABORT | `$F002` | `$F002` |
| NMI | `$F012` | `$F012` |
| RESET | — | **`$F01A`** |
| IRQ | `$F016` | `$F016` |
