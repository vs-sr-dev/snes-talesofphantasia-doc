# 01 — Overview: two cartridges, one title

*Tales of Phantasia* shipped twice in Japan on Nintendo hardware: as a
48-megabit Super Famicom cartridge in December 1995, and as a 64-megabit Game
Boy Advance cartridge in August 2003. This repository documents the structure
of both images and asks, with measurements rather than folklore, how much of
one survives in the other.

## Reference images

Everything in these documents was measured against these two files. No other
build was consulted, and nothing from either is redistributed here.

| | SNES | GBA |
|---|---|---|
| File | `Tales of Phantasia (Japan).sfc` | `Tales of Phantasia (Japan).gba` |
| Size | 6,291,456 bytes (48 Mbit) | 8,388,608 bytes (64 Mbit) |
| MD5 | `207cd1c0aaaca29faa389218b800f8fc` | `68bdd417dd5bf3d1c88fd0b2a800e17c` |
| SHA-1 | `fdecb234f416eb1cc1924e4f3d52c080c5bcd8d0` | `77823c36966c2330628ca2f03fcf681a1d3f9afa` |
| Header title | `TALES OF PHANTASIA` | `PHANTASIA` |
| Game code | `ATVJ` | `AN8J` |
| Maker code | `AF` | `AF` |
| Copier header | none | n/a |

The maker code `AF` is Namco on both machines — the one field that is literally
identical across eight years and two CPUs.

## Cartridge identity at a glance

| | SNES | GBA |
|---|---|---|
| CPU | Ricoh 5A22 (65816) | ARM7TDMI |
| Mapper / mode | **ExHiROM + FastROM** (`$35`) | flat 32 MB cartridge window |
| Save | 8 KiB battery-backed SRAM | (see [09](09-gba-cartridge.md)) |
| Cartridge checksum | `$7C57`, verifies | header complement `$20`, verifies |
| Bulk codec | in-house LZSS, types `$81` / `$83` | GBA BIOS `LZ77UnComp` / `RLUnComp` |
| Asset addressing | literal `bank:offset` at each call site | arrays of 32-bit ROM pointers |
| Audio | SPC700 driver + BRR sample banks | MusicPlayer2000 (M4A) + 8-bit PCM |
| Unused space | 1 byte | 49.6 KiB |

## What the images are made of

Coarse content map, produced by [`tools/rom_map.py`](../tools/rom_map.py) and
refined by the codec, BRR and LZ77 scanners. Sizes are of the regions as they
sit in the file.

### SNES — 6 MiB, addressed as two ExHiROM halves

```
0x000000-0x20FFFF   banks $C0-$E0   engine code, packed graphics, tables
0x210000-0x3F10DE   banks $E1-$FF   raw BRR sample banks (~1.2 MB detected)
  0x33BA66          bank  $F3       the SPC700 boot payload, packed
0x400000-0x5FFFFF   banks $40-$5F   the ExHiROM extension: a chained arena of
                                    packed asset blocks (817 of the 1089 found)
0x5FFFFF                            the last byte of the cartridge is data
```

### GBA — 8 MiB, flat

```
0x000000-0x0BFFFF   ARM/Thumb code, crt0, the two cartridge headers
0x0C0078, 0x0C0678  M4A voicegroups
0x0C0ED8            M4A song table, 144 entries
0x0C2000-0x25FFFF   8-bit signed PCM instrument samples (~0.8 MB detected)
0x260000-0x7C0000   LZ77/RLE-packed assets plus their pointer directories
                    (directory cluster around 0x5CA000-0x5D0000)
0x7F3985-0x7FFFFF   49.6 KiB of $00 fill
```

The two shapes are already telling. The SNES cartridge is packed to the last
byte: [`tools/leftovers.py`](../tools/leftovers.py) finds exactly one filler
byte at the end of a 6 MiB image and no run of `$00` or `$FF` longer than 256
bytes anywhere else. The GBA cartridge, on a part twice as large, ends with
almost 50 KiB of nothing.

## Where to go next

* Cartridge and memory mapping, including the ExHiROM oddity — [02](02-snes-cartridge.md)
* The boot path, from reset vector to the sound chip — [03](03-snes-boot.md)
* The block codec, fully specified and reimplemented — [04](04-snes-block-codec.md)
* How assets are addressed, and the block census — [05](05-snes-resources.md)
* Audio: the SPC700 payload and the BRR banks — [06](06-snes-audio.md)
* Text: the credit roll, decoded; the script, still open — [07](07-snes-text.md)
* Leftovers and small archaeology — [08](08-snes-leftovers.md)
* The GBA cartridge — [09](09-gba-cartridge.md)
* GBA formats: compression, directories, sound — [10](10-gba-formats.md)
* The comparison and the verdict — [11](11-snes-vs-gba.md)
* What is still unknown — [99](99-open-questions.md)
