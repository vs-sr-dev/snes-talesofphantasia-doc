# 11 — SNES vs GBA: how much of 1995 survives into 2003?

Report: [`reports/snes-gba-common.txt`](../reports/snes-gba-common.txt)
Tool: [`tools/rom_common.py`](../tools/rom_common.py)

The obvious guess, stated up front so it can be tested rather than assumed, is
that the 2003 Game Boy Advance version is a *port* — the same game rebuilt on
new hardware, reusing whatever data could be reused. The measurements do not
support that, but they do not support "entirely new" either. The honest
answer sits in between, and is more interesting than either.

## The structural comparison

| | SNES, 1995 | GBA, 2003 |
|---|---|---|
| Codec | bespoke LZSS, types `$81`/`$83`, decoder in cart | BIOS `LZ77UnComp` and `RLUnComp` |
| Packed share | 2.03 MB → 3.76 MB, 1089 blocks | 1.78 MB → 3.75 MB, ~2450 streams |
| Asset addressing | literal `bank:offset` at 99 call sites; **one** directory in 6 MB | 133 pointer arrays; directories everywhere |
| Sound driver | 14 KiB hand-written SPC700 image, packed in ROM | Nintendo MusicPlayer2000, 144 songs |
| Sound command path | 4-byte command + bit-7 toggle over `APUIO0-3` | M4A API |
| Sample format | BRR, ~1.2 MB raw | 8-bit signed PCM, ~0.8 MB |
| Sequences | 100 packed scripts behind a 3-byte directory | 144 M4A song headers |
| Image size | 6,291,456 bytes | 8,388,608 bytes |
| Filler in runs of 256 bytes or more | 2,380 bytes (0.038%) | 344,488 bytes (4.1%) |
| Trailing filler | 1 byte | 50,811 bytes |

Every layer of the stack was replaced. Not adapted — replaced, with the
platform's stock equivalent. That is the profile of a **rebuild**, not a port:
the GBA version was assembled by a team using the Nintendo SDK's normal
pipeline rather than by translating the Wolf Team engine.

Nothing about that is surprising once you look at the two CPUs — 65816 code
cannot be carried to an ARM7 — but it is worth noting that the *data* pipeline
was replaced too, and that is a choice rather than a necessity.

## The byte-level test

`tools/rom_common.py` indexes every 32-byte window of the SNES image and probes
the GBA image against it, extending each hit in both directions to its maximal
run.

```
6894 identical runs of 32 bytes or more, 413,395 bytes
  6876 trivial (flat fill, or four or fewer distinct values)   410,916 bytes
    18 non-trivial                                               2,479 bytes
```

**2,479 bytes.** 0.0296% of the GBA cartridge. Two unrelated 6–8 MB files will
share a great deal of zero fill and not much else; the trivial column is that,
and the whole non-trivial column would fit in three printed pages.

By itself this only proves that the assets were *re-encoded*, which was
inevitable: SNES 4bpp planar tiles, BGR555 palettes packed one way and GBA
tiles packed another will not match byte for byte even if they depict exactly
the same artwork. So a near-zero result is the expected outcome for a faithful
port and for a fresh build alike, and it cannot decide between them.

What *can* decide something is the content of those 18 runs.

## The one that matters

```
GBA 0x69DBA4   <->   SNES 0x2F1800   1024 bytes   entropy 7.20
```

A kilobyte, identical, with high entropy — that is not chance. And it has a
recognisable shape:

```
002f1900: 7a44 7a44 467c 467c 2d1e 452d 1e1e 2e2e
002f1910: 1e2f 2f45 5d54 455d 5555 5e5e 565f 5f45
...
002f1940: 6b6b 3535 5555 8b8b 4803 2213 0203 1213
```

1024 bytes is 256 entries of four bytes, and the four bytes read as
top-left / top-right / bottom-left / bottom-right tile indices. Groups like
`02 03 12 13` are two adjacent tiles on one row and the two directly below them
in a 16-wide tile sheet; `1d 1e 1d 1e` is a vertical repeat; `5d 54 45 5d` is a
corner piece. This is a **256-entry 2×2 metatile table** — the "chip"
definitions from which field and town maps are assembled.

That table crossed eight years and two consoles unchanged.

The next three non-trivial runs point the same way:

| Length | SNES | Looks like |
|---|---|---|
| 396 B | `0x0B20B5` | a low-valued terrain or attribute layer |
| 372 B | `0x0B2242` | ditto — values `$00`-`$13`, run-structured |
| 93 B | `0x0430FD` | 16-bit pairs on a coordinate grid, sprite placement |

Small, structural, map- and layout-shaped. Not graphics, not audio, not code.

## The verdict

The GBA *Tales of Phantasia* is a **rebuild that inherited the world data**.

* Its engine, its codec, its asset pipeline and its entire sound stack are
  new — and, notably, generic where the original was bespoke.
* Its graphics and audio were re-authored or at minimum re-encoded from source
  material, leaving no byte-level trace.
* But the tables that describe *how the world is put together* — metatile
  definitions, terrain layers, at least one sprite-placement list — were
  carried across verbatim, which means the two versions were built from a
  common design database rather than from a common code base.

So: not a port, not a game from scratch. Somewhere in Namco's 2003 pipeline
there was still a file describing how a town is built out of 2×2 tile chips,
and it was the same file as in 1995.

**Caveat, stated plainly.** 18 runs is a small sample, and this analysis only
sees data that survived *unchanged*. Anything re-serialised, re-ordered, or
widened from 8-bit to 16-bit fields is invisible to it, so the true amount of
inherited design data is a lower bound — possibly a very loose one. What is
established is the direction, not the quantity.
