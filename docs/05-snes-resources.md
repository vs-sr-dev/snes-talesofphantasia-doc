# 05 — How assets are addressed, and what is in the cartridge

Reports: [`snes-resource-calls.txt`](../reports/snes-resource-calls.txt),
[`snes-block-scan.txt`](../reports/snes-block-scan.txt),
[`snes-rom-map.txt`](../reports/snes-rom-map.txt)

## There is almost no file table

The structural fact that shapes everything else about this cartridge: **there
is no global resource directory, no index, no archive header.** With one
exception documented at the end of this page, an asset is fetched by putting
its cartridge address in registers as immediate operands and calling the
decoder.

```
        LDX #dest_offset          A2 lo hi
        LDA #dest_bank            A9 bb
        PHA / PLB                 48 AB
        LDY #source_offset        A0 lo hi
        LDA #source_bank          A9 ss
        JSL $C7F4CF               22 CF F4 C7
```

Because the two immediates sit directly in front of the `JSL`, the resource
list can be recovered mechanically. [`tools/res_calls.py`](../tools/res_calls.py)
walks every `22 CF F4 C7` in the image, reads back the operands, and then tries
to decode whatever they point at:

```
99 call sites, 94 resolved to a valid block, 76 distinct blocks
```

Five call sites compute their source at run time instead of using literals —
those are the paths that load map- or battle-specific data — and account for
the gap between 99 and 94.

This design has consequences that are visible elsewhere in the image. Assets
cannot be moved without editing code, which is one reason the cartridge is
packed so tightly ([08](08-snes-leftovers.md)), and it is the sharpest single
contrast with the GBA build, which uses ordinary pointer arrays
([10](10-gba-formats.md)).

## The loading idiom

Almost every call site follows the same twelve-line shape: decompress into
WRAM bank `$7F` at offset 0, then DMA the result somewhere. Taken from
`$C0:7AA2`:

```
PHB
LDX #$0000
LDA #$7F / PHA / PLB
LDY #$0000 / LDA #$D6
JSL $C7F4CF                ; -> $7F:0000
PLB
LDA #$01   / STA $4300     ; DMAP0  : 2 registers, write once
LDA #$18   / STA $4301     ; BBAD0  : $2118 (VRAM data)
LDX #$0000 / STX $4302     ; A1T0   : $0000
LDA #$7F   / STA $4304     ; A1B0   : bank $7F
LDX #size  / STX $4305     ; DAS0
LDX #vaddr / STX $2116     ; VMADD
LDA #$01   / STA $420B     ; go
```

WRAM `$7F:0000` is the universal staging buffer, which is why almost every
block in the cartridge unpacks to 32 KiB or less; the handful of larger ones —
the biggest is 57,344 bytes at `0x400000` — target bank `$7E` instead, where
there is a full 64 KiB to land in.

### 64-byte routine slots

Several of these loaders are laid out on a fixed 64-byte grid — the call sites
at `$C0:7AA2`, `$C0:7AE2`, `$C0:7B22`, `$C0:7B62`, `$C0:7BA2`, `$C0:7BE2`,
`$C0:7C22` are exactly `$40` apart, and two shorter runs of three exist at
`$C3:D0B2` and `$C3:DC24`. Slots that need less than 64 bytes are padded with
`NOP`, which explains the regular eight-byte `NOP` runs at `$C1:02A4`,
`$C1:02E4`, `$C1:0324`, `$C1:0364` — also 64 bytes apart. The engine evidently
calls these by index into the table rather than by name.

## The block census

[`tools/top_lzss.py --scan`](../tools/top_lzss.py) tries the codec at every
offset in the image and keeps the results that decode cleanly to their declared
size.

```
1089 blocks, 2,032,803 packed bytes -> 3,758,965 unpacked bytes
   974 of type $83, 115 of type $81
```

So roughly a third of the cartridge is packed data that inflates to about 3.7
MiB — most of the game's graphics, tilemaps and tables — and it does so with a
mean ratio of about 1.85×.

### Where the blocks live

| Region | Banks | Blocks | Content |
|---|---|---|---|
| `0x000000-0x20FFFF` | `$C0-$E0` | 59 | engine code with packed data between routines |
| `0x210000-0x3FFFFF` | `$E1-$FF` | 213 | raw BRR banks **plus** the packed sound scripts |
| `0x400000-0x5FFFFF` | `$40-$5F` | **817** | the ExHiROM extension, a packed-asset arena |

Only four of the 1089 blocks fall inside a span the BRR scanner also claims, so
raw samples and packed blocks do not overlap — they interleave. Banks `$E8`
through `$EC` in particular are almost entirely packed data (the sound scripts,
see below), sandwiched between the sample banks on either side.

### The extension is a chain, not an archive

The 817 blocks in the ExHiROM extension are laid end to end. Measuring the gap
between the end of one block (`offset + 9 + packed`) and the start of the next:

```
gap == 0        742 pairs
gap == 1 or 2     7 pairs
larger gaps      67 pairs
```

742 of 816 consecutive pairs are exactly adjacent. The remaining gaps are
mostly bank-boundary alignment and a handful of large jumps where a different
kind of data intervenes. That is an arena written by a packing tool that
appended blocks one after another — the closest thing this cartridge has to an
archive, but with the table of contents living in the code rather than in the
data.

## One real directory does exist

[`tools/dir_scan.py`](../tools/dir_scan.py) looks for runs of three-byte long
addresses (u16 offset, u8 bank) in which *every* entry decodes as a block. That
is a strict test — random bytes essentially never produce a long run of valid
block headers — and across the whole 6 MiB image it finds exactly one large
hit:

```
0x280000   100 entries   targets in banks $E8-$EC   411,596 unpacked bytes
```

`$E8:0000` is a **100-entry table**, three bytes per entry, immediately
followed at `0x28012C` by the chain of blocks it indexes. All 100 entries
resolve; entry 100 does not, which is how we know the table ends exactly where
the data begins. Sizes run from 189 to about 7 KB unpacked, the targets sit in
the audio banks, and the whole set inflates to 402 KiB — the profile of a
**sequence directory**: one packed music or sound-effect script per entry,
sitting alongside the raw BRR sample banks that the same region holds
([06](06-snes-audio.md)).

Entry 99 is the only block in the cartridge of type `$80` — a stored block, 189
bytes in and 189 out ([04](04-snes-block-codec.md)).

Two much shorter runs also pass the test, at `$C2:8D57` (8 entries) and
`$C6:6BEF` (12 entries, all in banks `$49`-`$4A`). Both sit between subroutines
rather than at the head of a data region. The second looks like a genuine
local table — the bytes immediately before it are `PLP / RTS` and immediately
after are more code — but with runs this short, coincidence cannot be excluded.

**Open:** the 817 blocks in the ExHiROM extension still have no directory. The
same scan with four-byte entries finds *nothing at all* anywhere in the image,
so whatever indexes the extension is not a contiguous array of long addresses
in either width. Parallel 16-bit offset and 8-bit bank arrays, or run-time
chaining from a region start, remain the likely candidates. See
[99](99-open-questions.md).
