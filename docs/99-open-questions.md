# 99 — Open questions

What this pass did not settle, with the evidence that exists and the line of
attack that looks most promising. Anything listed here is *not* claimed
elsewhere in these documents.

## The Japanese script and its font

The largest gap. The credit roll is fully decoded ([07](07-snes-text.md)) but
that is 735 bytes of ASCII; the rest of the game's text is in a private
encoding and has not been located.

Ruled out so far:

* Plain Shift-JIS anywhere in the raw image.
* A fixed-pitch 12×12 1bpp glyph bank in the raw image — the direct detector
  (twelve two-byte rows with a blank right margin, at a 24-byte stride) finds
  one candidate in 6 MiB, at `0x0EF900`, and it sits inside a BRR span.
* Statistical detection over the 1089 decompressed blocks. Plenty of
  low-entropy candidates, none with the byte distribution of prose.

**Attack:** find the Japanese counterpart of `$C0:9930`, i.e. the routine that
converts a character code into a glyph address. `$C0:9930` does
`char * 8 + $0100` on a VRAM word address; the kanji renderer will do something
analogous with a bigger multiplier — 24 or 32 — and probably against a WRAM
buffer rather than VRAM. Searching for `WRMPYA`/`WRMPYB` set-ups with a small
constant multiplier, or for the shift-and-add sequences that stand in for them,
should surface it. From there the font base, the glyph geometry and the
control-code set fall out together, and the script blocks become identifiable
by which resource the dialogue loader fetches.

## How the ExHiROM extension is indexed

817 packed blocks sit in `0x400000-0x5FFFFF`, laid end to end (742 of 816
consecutive pairs are exactly adjacent). Only four call sites in the whole
image reference a bank in the `$40`-`$5F` range with a literal operand, so
almost all of that arena is reached some other way.

**Progress since the first pass.** Three-byte directories *are* used for the
extension: `$C2:8D57` (8 slots) and `$C6:6BEF` (12 slots) both index blocks in
banks `$45`, `$49` and `$4A`, and every entry in them unpacks to exactly 2,048
bytes ([05](05-snes-resources.md)). So the mechanism exists — there is simply
not enough of it. The four known directories cover 147 blocks in total, of
which 20 are in the extension. That leaves **797 extension blocks
unaccounted for.**

Ruled out:

* Four-byte long addresses — `tools/dir_scan.py --stride 4` finds nothing
  anywhere in the image, so long addresses are only ever stored three wide.
* A single large directory of any kind. If one existed it would have to be
  either dense (and the stride-3 scan would see it) or sparse with `$00:0000`
  holes (which the scan now handles).

**Attack:** the five `JSL $C7F4CF` call sites that do *not* use literal
operands ([`reports/snes-resource-calls.txt`](../reports/snes-resource-calls.txt))
compute their source at run time. Disassembling backwards from those five
should reveal the scheme directly. Parallel arrays — a 16-bit offset table and
a separate 8-bit bank table — remain the obvious candidate, and would be
invisible to any scan that assumes interleaved entries. A second possibility
worth testing cheaply: since the arena is a chain, an index may store only a
*start* address and a count, with the loader walking `offset + 9 + packed` from
block to block.

## Streamed audio

*Tales of Phantasia* is remembered for a sung opening theme and spoken battle
lines on hardware with 64 KiB of sound RAM. Doing that requires feeding BRR
data to the APU continuously through the four I/O ports while the driver plays.

What exists: 1.2 MB of raw BRR, a 14 KiB driver leaving ~48 KiB for samples and
echo, a command interface used 102 times, and 188 accesses to `$2140`-`$2143`
across the image.

**Attack:** the streaming path will not look like `$C0:1F54`. It will be a
tight loop that writes a data byte and polls a port, running from a timer IRQ
or an HDMA-synchronised handler rather than from the frame loop. Cross-
referencing the `$2140`-`$2143` accesses that are *not* inside `$C0:1F54`,
`$C0:1FB7` or `$00:F120` would narrow it to a handful of routines. The SPC700
side is also available — `tools/spc_boot.py --dump-dir` writes out the driver
image, and a SPC700 disassembler would show which port handler it installs.

## The one-byte overshoot

21 of 74 blocks decode to exactly one byte more than the size recorded at `+5`
of the header ([04](04-snes-block-codec.md)). The decoder is driven only by
the packed size and never reads `+5` on the compressed paths, so it is
harmless, but a systematic `+1` in 28% of blocks and never `+2` is too regular
to be noise in the source data. Most likely an off-by-one in the original
packing tool's bookkeeping. Confirming that would need a matching *compressor*
that reproduces the shipped streams byte for byte.

## GBA: the unclassified directories

`tools/gba_tables.py` finds 133 pointer arrays. Several of the large ones
index data that is *not* BIOS-compressed — `0x270DA0` (186 entries, all
starting `$01`), `0x659C64` (176 entries, all `$43`), `0x7C4DF8` (89 entries,
all `$B5`). Uniform first bytes mean uniform record types, so each of these is
one asset class whose format is simply not identified yet. They are probably
the most tractable open item in this whole list.

## Not attempted at all

* SRAM save layout on either version (8 KiB battery on the SNES cart).
* The battle system's data tables on either version.
* Graphics: no tile or palette format work beyond confirming that the packed
  blocks contain planar tile data.
* The GBA build's own text handling, which was not examined.
