# 08 — Leftovers and small archaeology

Report: [`reports/snes-leftovers.txt`](../reports/snes-leftovers.txt)
Tool: [`tools/leftovers.py`](../tools/leftovers.py)

Finished cartridges do not usually carry much of their own history. This one
carries a little, and what it carries is consistent: a project that filled its
mask ROM to the brim and shipped with the scaffolding still in place.

## A cartridge with nothing left over

```
$00 runs of 256 bytes or more :   5 runs,  2,124 bytes
$FF runs of 256 bytes or more :   1 run,     256 bytes
trailing filler at the end    :   1 byte
```

Six filler runs in 6,291,456 bytes, totalling 2,380 bytes — **0.038% of the
cartridge**. The last byte before the end of the image is data; the very last
byte of the file is a single filler byte at `0x5FFFFF`.

And the data that runs right up to the end is not padding-shaped either. The
final 128 bytes are 2bpp tile rows:

```
005fffb0: 0000 0000 0000 0000 0808 141c 2a36 141c
005fffc0: 0808 0000 0000 0000 0800 1c00 3e00 1c00
005fffd0: 0800 0000 0000 0808 141c 2a36 5d63 2a36
005fffe0: 141c 0808 0000 0800 1c00 3e00 7f00 3e00
005ffff0: 1c00 0800 d6ff ffff e4ff 787f ff11 d8ff
```

Read as bitplane pairs, `08 / 1C / 3E / 7F / 3E / 1C / 08` is a diamond
expanding and contracting — the frames of a sparkle or twinkle sprite. The last
useful thing on the cartridge is an animation, placed there because that was
the only hole left.

For contrast, the 2003 GBA cartridge has 344 KiB of `$00` in runs of 256 bytes
or more, and ends with 49.6 KiB of nothing.

## `NOP` sleds

`$EA` is the 65816 `NOP`. Runs of eight or more:

```
49 runs, 526 bytes total
```

They fall into two clearly different groups.

### Slot padding

The engine has arrays of fixed-size 64-byte routine slots
([05](05-snes-resources.md)). The runs at `$C1:02A4`, `$C1:02E4`, `$C1:0324`,
`$C1:0364` are eight bytes each and exactly `$40` apart — tail padding of
consecutive slots that did not need their full allocation. There are several
of these clusters, and they account for most of the 49 runs.

### Removed code

Three runs are too long and too oddly placed to be slot padding.

**`$C0:BFB6`, 30 bytes.** Directly before the game's main loop, immediately
after `JSL $C9D952` (wait for vblank) and immediately before
`LDA $4212 / BIT #$01`:

```
C0:BFB2  JSL $C9D952
C0:BFB6  NOP x30
C0:BFD4  LDA $4212 / BIT #$01 ...
```

Thirty bytes is room for roughly ten instructions of set-up that used to run
exactly once, at the last moment before the game starts.

**`$C0:8787`, 32 bytes.** Also straight after a hand-rolled vblank wait:

```
C0:8777  SEP #$20 / LDA #$00 / PHA / PLB
C0:877D  LDA $4212 / BMI $877D      wait for vblank to end
C0:8782  LDA $4212 / BPL $8782      wait for vblank to start
C0:8787  NOP x32
```

**`$C3:BB33`, 60 bytes** — the longest in the image. It sits in the middle of a
DMA set-up sequence, between `STX $2116` (the VRAM destination) and whatever
was meant to follow:

```
C3:BB27  LDX #$0800 / STX $4305     ; transfer size
C3:BB2D  LDX #$5C00 / STX $2116     ; VRAM address $5C00
C3:BB33  NOP x60
```

Sixty bytes of nothing between setting up a transfer and starting it is not
timing padding. Something was cut here late enough that re-assembling was not
worth it.

And a fourth, smaller one worth naming because of where it is: three `NOP`s at
`$C0:1F8D`, inside the retry path of the APU command routine
([03](03-snes-boot.md)) — the branch taken when the sound driver has not yet
acknowledged the previous command.

## The header that was never finished

The copy of the cartridge header at `0x00FFB0` still carries
`checksum $0000 / complement $FFFF`, the placeholder a build tool writes before
its checksum pass runs. The pass filled in only the ExHiROM slot at
`0x40FFB0`, which is the one the console actually reads
([02](02-snes-cartridge.md)). The stub survives because the whole 4 KiB boot
page around it had to be duplicated anyway.

## Four loops that are the same loop

The block decoder contains its inner loop four times over
([04](04-snes-block-codec.md)): twice for type `$81` and twice for type `$83`,
each pair differing in exactly two bytes — the bank operands of a single `MVN`
instruction. It is not a leftover so much as a fossil of a constraint: the
65816's block-move opcode encodes its banks immediately, so a routine that must
write to either `$7E` or `$7F` has to carry two copies of everything downstream
of that instruction.

## No strings, no debug text

Beyond the header and the credit roll, the cartridge contains no readable
ASCII at all — no filenames, no build stamps, no assertion text, no debug menu
strings. The same is true of the GBA image. Neither build shipped with any of
its toolchain's fingerprints.
