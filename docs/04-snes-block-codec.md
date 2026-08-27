# 04 — The block codec

**Status: verified.** A reimplementation in
[`tools/top_lzss.py`](../tools/top_lzss.py) reproduces the declared output size
for every block the game itself loads, and the two disagreements that remain
are explained below rather than hand-waved.

Original: `$C7:F4CF`-`$C7:F697`, 457 bytes of 65816. Full listing in
[`reports/snes-decoder-disasm.txt`](../reports/snes-decoder-disasm.txt).

> This document covers **this cartridge's** implementation: its addresses, its
> `MVN` idiom, its four near-identical loops and its verification. The format
> itself is not unique to this game — the 1997 PlayStation *Tales of Destiny*
> ships the same nine-byte header, the same method numbering in its low bits,
> the same 4 KiB window and the same run-escape constants — and is documented
> once, with a decoder that handles both dialects, at
> [tales-blockcodec-doc](https://github.com/vs-sr-dev/tales-blockcodec-doc).
> Notably, the 2003 Game Boy Advance rebuild of this same title does **not**
> use it ([10](10-gba-formats.md)): the codec followed the team, not the
> series.

## Calling convention

```
A  = source bank        ($C0-$FF or $40-$5F, see docs/02)
Y  = source offset within that bank
DB = destination bank   (always $7E or $7F in this game)
X  = destination offset
JSL $C7F4CF
```

The routine builds two long pointers in direct page — `$7B/$7C/$7D` and
`$7E/$7F/$80` — that address the same stream one byte apart, so that a
two-byte token can be fetched with a single index register. Scratch bytes
`$68`, `$6A`, `$6B`, `$6C`, `$6D` hold the end offset, the control-bit shift
register and the length staging area.

## Block header

Every block starts with the same nine bytes.

| Offset | Size | Field |
|---|---|---|
| `+0` | u8 | type: `$81` = LZSS, `$83` = LZSS + RLE, anything else = stored |
| `+1` | u32 | packed size — the number of payload bytes |
| `+5` | u32 | unpacked size |
| `+9` | — | payload begins |

Only the low 16 bits of each size are ever read; the decoder loads them with a
16-bit `LDA` and the upper halves are `$0000` in every block observed. The
payload always starts at `+9` regardless of type, which is why the routine
loads the constants `8` and `9` into the low bytes of its two pointers: the
index register still points at the header, so `pointer_base + Y` lands on the
payload.

For type `$81` and `$83` the decoder is driven **only** by the packed size; it
never reads `+5`. The stored path is the only one that uses it.

## The LZSS stream (`$81`)

Byte-aligned. A control byte is fetched whenever the shift register empties;
its bits are consumed **least-significant first**.

| Control bit | Meaning |
|---|---|
| `1` | copy one literal byte |
| `0` | a two-byte back-reference follows |

The back-reference is

```
b0 = distance & 0xFF
b1 = ((length - 3) << 4) | (distance >> 8)

distance = b0 | ((b1 & 0x0F) << 8)      12 bits, 1..4095, counted backwards
length   = (b1 >> 4) + 3                3..18
```

A 4 KiB window with 3–18 byte matches: the classic LZSS parameter set, with
the two fields packed the opposite way round from the GBA BIOS format
(`$10`) that the 2003 port would later use ([10](10-gba-formats.md)).

### Two things the assembly does that a portable decoder does not

**The length nibble is cancelled arithmetically.** Rather than masking the
high nibble off before subtracting, the routine subtracts the whole 16-bit
token and adds it back through a scratch word:

```
LDA [$7E],Y      ; b1
AND #$F0
STA $6C          ; $6C = b1 & $F0, and $6D was zeroed at entry
REP #$20
TXA
ADC $6B          ; 16-bit read of $6B: low = 0, high = b1 & $F0
SEC
SBC [$7B],Y      ; 16-bit read of the token: b0 | (b1 << 8)
```

Because `$6B` reads as `(b1 & $F0) << 8` and the token's own high byte carries
the same nibble in the same position, the two cancel exactly and what is left
is `X - (b0 | ((b1 & $0F) << 8))` — the source address. The length is then
recovered from `$6C` with four `LSR`s. It saves an `AND` and a register spill
per match.

**Matches are copied with `MVN`.** The 65816 block-move instruction does the
back-reference:

```
TXY              ; Y = destination
TAX              ; X = source (destination - distance)
LDA $6C
LSR A x4         ; A = length - 3
INC A / INC A    ; A = length - 1
MVN $7F,$7F      ; move A+1 bytes, both banks fixed at $7F
```

`MVN` transfers `A+1` bytes and leaves `X` and `Y` past the end, so `TYX`
afterwards advances the write pointer for free. The bank operands are baked
into the opcode, which is why the routine exists **twice**: `$C7:F4F0` uses
`MVN $7F,$7F` and `$C7:F54E` is a byte-for-byte copy with `MVN $7E,$7E`,
selected at entry by a `PHB / PLA / CMP #$7E`. Type `$83` has the same pair of
twins at `$C7:F5CE` and `$C7:F651`.

The duplication is exact, and measurably so: the `$81` loops at `$C7:F50A` and
`$C7:F54E` are 68 bytes each and differ in **two bytes**, the `MVN` operands;
the `$83` loops at `$C7:F5CE` and `$C7:F651` are 71 bytes each and differ in
the same two. Four near-identical loops in one 457-byte routine, purely so
that the block move can stay a single instruction.

## The RLE extension (`$83`)

Type `$83` reserves `b1 >= $F0`, which in the plain format would have meant
length 18 with a distance in the top page, for run-length fills.

```
b1 = $Fn, n != 0    ->  emit b0, (n + 3) times          token is 2 bytes
b1 = $F0            ->  emit b2, (b0 + 19) times        token is 3 bytes
```

The odd `+3` and `+19` are the same `MVN` idiom again: the routine stores the
fill byte once at `X`, sets the move source to `X` and the destination to
`X+1`, and lets a single `MVN` of `A+1` bytes propagate it forward. Total
bytes written is therefore always the register value plus two. Short runs
cover 4–18 bytes and long runs 19–274, so the two forms are contiguous with no
redundant encoding.

Type `$83` accounts for the overwhelming majority of blocks in the cartridge —
**974 of the 1089** the scanner finds, against 115 of type `$81`. The plain
variant appears only where the packer decided the RLE escape was not worth the
length code it costs.

## The stored path

Any type byte that is neither `$81` nor `$83` falls through to `$C7:F592`,
which reads the count from `+5` and copies that many bytes from `+9` verbatim.
It is used, though rarely. Of the 147 blocks reachable from the cartridge's
four directories ([05](05-snes-resources.md)) the type mix is 120 `$83`,
24 `$81` and **three `$80`**: `$49:5A00` and `$49:6209`, both 2,048 bytes in
and 2,048 out, and `$EC:BF6B` at 189 bytes each way. All three are payloads the
packer could not shrink, so it stored them verbatim and set a type byte outside
the two compressed codes.

Note that the whole-image scan in `top_lzss.py --scan` only looks for `$81` and
`$83`, so the 1089-block census below does not include stored blocks; they are
found only by following a directory.

## Verification

`tools/top_lzss.py` implements the specification above from scratch. Run
against the 74 distinct blocks that the code loads by literal address
([05](05-snes-resources.md)):

| Result | Blocks |
|---|---|
| produced size == declared unpacked size | 53 |
| produced size == declared + 1 | 21 |
| any other outcome | 0 |

Never short, never more than one byte long. The one-byte overshoot is a
property of the data, not of the decoder: the loop terminates when the *input*
is exhausted, and the final token of those 21 blocks legitimately writes one
byte past the size recorded at `+5`. Since the `+5` field is not read on this
path and the destination is a 32 KiB scratch buffer in WRAM, the extra byte is
harmless and the game never sees it. Treat `+5` as advisory metadata written
by the packing tool.

Nudging the end condition by ±1 byte makes things strictly worse (45 exact and
8 short at −1; complete collapse at −2), which is a useful negative control
that the loop bound is right.

## Trying it

```sh
python tools/top_lzss.py <rom> 0x33BA66 -o spc.bin   # the sound driver payload
python tools/top_lzss.py <rom> --scan                # every block in the image
```
