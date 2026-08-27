# 10 — GBA formats: compression, directories, sound

Report: [`reports/gba-compression.txt`](../reports/gba-compression.txt)
Tool: [`tools/gba_compress.py`](../tools/gba_compress.py)

Where the 1995 cartridge is bespoke everywhere, the 2003 one is stock
everywhere. That is the single most useful thing to know about it.

## Compression: the BIOS does it

The GBA build does not carry a decompressor. It uses the ones in the console's
boot ROM, reached through `SWI $11` / `SWI $12` (`LZ77UnCompWram` /
`LZ77UnCompVram`) and `SWI $14` / `SWI $15` (`RLUnComp`).

Scanning for well-formed BIOS streams that produce at least 256 bytes:

```
2457 streams
1,776,647 packed bytes -> 3,749,035 unpacked bytes
21.2% of the image is LZ77 payload
```

(A handful of those "streams" have a ratio below 1.0 and are false positives —
random bytes that happen to parse. The bulk, with ratios between 1.5× and 6×,
are real.)

The BIOS LZ77 format and the SNES cartridge's own `$81`/`$83` format are the
same *idea* — 12-bit distance, 4-bit length, one control byte per eight tokens —
but they are not compatible, and the differences are the kind that only appear
when two people solve the same problem independently:

| | SNES `$81`/`$83` | GBA BIOS `$10` |
|---|---|---|
| Header | 9 bytes: type, u32 packed, u32 unpacked | 4 bytes: type, u24 unpacked |
| Control bits consumed | LSB first | MSB first |
| Control bit = 1 means | literal | back-reference |
| Length field | `b1 >> 4`, plus 3 | `b0 >> 4`, plus 3 |
| Distance field | `b0 \| (b1 & $0F) << 8` | `((b0 & $0F) << 8) \| b1`, plus 1 |
| Loop terminates on | input exhausted | output size reached |
| RLE | folded into type `$83` | a separate BIOS service |

Everything that can be reversed has been. Nothing was carried across.

Applying the SNES header test to the GBA image finds 35 candidate `$81`/`$83`
headers in 8 MiB — a rate consistent with chance, and none of them decode into
anything.

## Assets are indexed by pointer arrays

The other structural inversion. The SNES game hard-codes `bank:offset` pairs
into its code and has one directory in the entire cartridge
([05](05-snes-resources.md)); the GBA game uses ordinary arrays of 32-bit ROM
pointers, and has a lot of them. Scanning for ascending runs of values in the
`0x08000000-0x08800000` cartridge window:

```
133 tables of 16 entries or more
```

with a dense cluster around `0x5CA000-0x5D0000`. Spot-checking the largest:

| Table | Entries | Targets |
|---|---|---|
| `0x270AAC` | 186 | **186 of 186** decode as BIOS LZ77 |
| `0x5CC1BC` | 201 | 115 LZ77 (`$10`) + 86 RLE (`$30`) — every entry is one or the other |
| `0x5CB26C` | 85 | 47 RLE + 38 LZ77 |
| `0x5CAB74` | 96 | 73 RLE + 23 LZ77 |
| `0x270DA0` | 186 | uniform `$01` first byte — a directory of some uncompressed record type |
| `0x7DCE94` | 385 | mixed; the largest table in the image |

Full listing: [`reports/gba-tables.txt`](../reports/gba-tables.txt), produced by
[`tools/gba_tables.py`](../tools/gba_tables.py).

A directory whose 186 entries *all* resolve to valid compressed streams is not
a coincidence. This is a conventional, tool-generated asset pipeline, and it
is the reason the GBA image can afford 344 KiB of slack: nothing has to be
placed by hand.

## Sound: MusicPlayer2000

The GBA build uses Nintendo's standard sound driver, the one usually called
**M4A** or *MusicPlayer2000* (and, by the community tooling built around it,
"Sappy"). Searching for the driver's characteristic song table — an array of
eight-byte entries whose first word points at a song header of the form
`u8 tracks, u8 blocks, u8 priority, u8 reverb, u32 voicegroup`, followed by one
ROM pointer per track — finds exactly one:

```
song table at 0x0C0ED8, 144 entries, spanning 0x0C0ED8-0x0C1357
```

The first entries look like this:

```
song   0 -> 0x2525BC  tracks=1 blocks=0 prio=20 reverb=0 voicegroup=0x0C0078
song   2 -> 0x25260C  tracks=1 blocks=0 prio=20 reverb=0 voicegroup=0x0C0678
```

Three distinct voicegroups are referenced across the 144 songs — `0x0BF07C`,
`0x0C0078` and `0x0C0678` — and the PCM sample pool starts at `0x0C2000`,
immediately after them, exactly where an M4A build puts it.

Sample data is 8-bit signed PCM for the DirectSound channels. A smoothness
sweep (mean absolute sample-to-sample delta against dynamic range, over 4 KiB
windows) finds 46 regions totalling about 827 KiB, running from `0x0C2000` to
roughly `0x260000`.

So the audio stacks are unrelated end to end: a hand-written 14 KiB SPC700
driver with a bespoke command protocol and 1.2 MB of BRR on one side; the
stock Nintendo sequencer with 144 songs and 0.8 MB of PCM on the other.
