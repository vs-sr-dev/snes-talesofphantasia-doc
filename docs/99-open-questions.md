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

Ruled out:

* A contiguous directory of three-byte long addresses. `tools/dir_scan.py`
  finds only the 100-entry sound table at `$E8:0000` plus two runs too short to
  trust.
* The same with four-byte entries — zero hits anywhere in the image.

**Attack:** the five `JSL $C7F4CF` call sites that do *not* use literal
operands ([`reports/snes-resource-calls.txt`](../reports/snes-resource-calls.txt))
compute their source at run time. Disassembling backwards from those five
should reveal the indexing scheme directly. Parallel arrays — a 16-bit offset
table and a separate 8-bit bank table — are the obvious candidate, and would
be invisible to a scan that assumes interleaved entries.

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

## The two short directories

`$C2:8D57` (8 entries) and `$C6:6BEF` (12 entries, banks `$49`-`$4A`) pass the
strict all-entries-decode test but are short enough that coincidence cannot be
ruled out. `$C6:6BEF` is bracketed by `PLP / RTS` before and code after, which
is what a genuine local table looks like. Reading the code around both would
settle it in a few minutes.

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
