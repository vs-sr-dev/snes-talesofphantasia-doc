# Tales of Phantasia — SNES & GBA structural documentation

Reverse-engineering notes on the two Japanese Nintendo releases of Namco / Wolf
Team's **Tales of Phantasia**: the 48-megabit Super Famicom cartridge (1995)
and the 64-megabit Game Boy Advance cartridge (2003).

This repository is **documentation and analysis only**. It contains no ROM, no
extracted asset, no patch and no translation. The tools operate on an image you
supply yourself; every number quoted in the documents was produced by running
them, and the output is committed under [`reports/`](reports/) so the claims can
be checked without owning either cartridge.

There is **no porting, BYOA or modding intent**. The goal is a written record of
how these two builds are put together, and of what the second one inherited from
the first.

---

## TL;DR — what these cartridges actually are

| | SNES, 1995 | GBA, 2003 |
|---|---|---|
| Size / mapping | 6 MiB, **ExHiROM + FastROM** (`$35`) — one of only two commercial ExHiROM games | 8 MiB, flat |
| Enhancement chip | **none** — plain mask ROM, 5A22 + SPC700 only | n/a |
| Codec | in-house LZSS, types `$81` / `$83`, 457-byte decoder at `$C7:F4CF` — [documented on its own](https://github.com/vs-sr-dev/tales-blockcodec-doc) | GBA BIOS `LZ77UnComp` / `RLUnComp` |
| Asset addressing | literal `bank:offset` immediates at 99 call sites; four small **sparse** directories covering 147 of 1089 blocks | 133 pointer arrays |
| Audio | hand-written 14 KiB SPC700 driver, ~1.2 MB of raw BRR | Nintendo MusicPlayer2000, 144 songs, ~0.8 MB PCM |
| Filler (runs of 256 bytes or more) | **2,380 bytes in 6 MiB** — 0.038% | 344,488 bytes in 8 MiB — 4.1%, plus a 49.6 KiB tail |
| Shared data | — | **2,479 bytes**, 0.03% — but one of them is a 1 KiB metatile table |

Two structural facts carry most of the weight.

**The 1995 cartridge has no file system.** The usual way to fetch an asset is
to put a literal cartridge address into registers and call one decompressor;
the four local directories that do exist are sparse three-byte tables covering
147 of the 1089 blocks. That makes the ROM a flat address space held together
by immediates in code, and it is the sharpest single contrast with the 2003
build, which uses ordinary pointer directories throughout.

**The 2003 cartridge is a rebuild, not a port** — every layer was replaced with
the platform's stock equivalent — **but it inherited the world data.** A
256-entry, 2×2 metatile table survives byte-for-byte across eight years and two
CPU architectures. See [11](docs/11-snes-vs-gba.md).

Start at [docs/01-overview.md](docs/01-overview.md).

---

## Documents

| Document | Contents |
|---|---|
| [01 — Overview](docs/01-overview.md) | Both cartridges, hashes, region maps |
| [02 — SNES cartridge](docs/02-snes-cartridge.md) | ExHiROM, the header written twice, the duplicated boot page |
| [03 — SNES boot](docs/03-snes-boot.md) | Reset, the direct-page trick, the APU command protocol |
| [04 — The block codec](docs/04-snes-block-codec.md) | Full specification, the `MVN` idiom, verification — the format on its own is in [tales-blockcodec-doc](https://github.com/vs-sr-dev/tales-blockcodec-doc) |
| [05 — Resources](docs/05-snes-resources.md) | No file table; the block census; the one real directory |
| [06 — Audio](docs/06-snes-audio.md) | The SPC700 boot payload decoded; the BRR banks mapped |
| [07 — Text](docs/07-snes-text.md) | The credit roll, fully decoded — and who it names |
| [08 — Leftovers](docs/08-snes-leftovers.md) | `NOP` sleds, the unfinished header, a cartridge with no slack |
| [09 — GBA cartridge](docs/09-gba-cartridge.md) | Two headers, crt0, region map |
| [10 — GBA formats](docs/10-gba-formats.md) | BIOS compression, pointer directories, MusicPlayer2000 |
| [11 — SNES vs GBA](docs/11-snes-vs-gba.md) | The comparison, and what it means |
| [99 — Open questions](docs/99-open-questions.md) | What is still unknown, and how to attack it |

## Tools

Dependency-free Python 3 under [`tools/`](tools/). Nothing bundles game data.

```sh
export TOP_SNES="/path/to/Tales of Phantasia (Japan).sfc"
export TOP_GBA="/path/to/Tales of Phantasia (Japan).gba"

# cartridge identity
python tools/snes_header.py  "$TOP_SNES"      # every header slot, checksum verified
python tools/gba_header.py   "$TOP_GBA"       # both GBA headers, logo, entry chain
python tools/rom_map.py      "$TOP_SNES"      # block-entropy content map

# the SNES block codec
python tools/top_lzss.py     "$TOP_SNES" 0x33BA66 -o spc.bin
python tools/top_lzss.py     "$TOP_SNES" --scan   # every block in the image
python tools/res_calls.py    "$TOP_SNES"          # resource list, from the call sites
python tools/dir_scan.py     "$TOP_SNES"          # directories of packed blocks

# audio
python tools/spc_boot.py     "$TOP_SNES" --dump-dir spc/
python tools/brr_scan.py     "$TOP_SNES" --min 200

# text, code, archaeology
python tools/credits.py      "$TOP_SNES"
python tools/dis65816.py     "$TOP_SNES" 0xF01A 130 --pc=F01A --bank=00
python tools/tileview.py     "$TOP_SNES" 0x0C0000 --bpp 2 --tiles 32
python tools/leftovers.py    "$TOP_SNES"

# the GBA side, and the comparison
python tools/gba_compress.py "$TOP_GBA" --list
python tools/gba_tables.py   "$TOP_GBA"
python tools/rom_common.py   "$TOP_SNES" "$TOP_GBA"
```

## Confidence

Claims in these documents are labelled:

* **Verified** — a reimplementation reproduces the format over the whole
  relevant corpus, and the disagreements are enumerated.
* **Consistent** — the model explains every sample checked, but has not been
  exhaustively proven.
* **Open** — observed but not explained. Everything of this kind is collected
  in [99](docs/99-open-questions.md) rather than softened in place.

| Subject | Status | Coverage |
|---|---|---|
| SNES cartridge header, mapping, checksum | Verified | both header slots; checksum recomputed |
| Duplicated boot page | Verified | byte-compared, `$F000-$FFDB` + `$FFE0-$FFFF` |
| Block codec `$81` / `$83` / stored | Verified | 74 / 74 blocks; 53 exact, 21 with a documented +1 |
| Block census | Consistent | 1089 blocks found by exhaustive decode |
| SPC700 boot payload | Verified | 14,551 of 14,551 bytes accounted for |
| Credit roll format | Verified | 22 / 22 records, width byte checks out |
| BRR sample map | Consistent | validated by decoding to PCM, with a negative control |
| Directories (4 sparse tables) | Verified | 147 / 147 populated slots decode; each table ends cleanly |
| GBA header, crt0, compression, M4A table | Consistent | scans reproduced in `reports/` |
| SNES ↔ GBA shared data | Verified | exhaustive 32-byte window comparison |
| The Japanese script and its font | **Open** | not located |
| Indexing of the ExHiROM extension | **Open** | 20 of 817 blocks indexed; 797 unaccounted for |
| Streamed vocal / voice audio path | **Open** | ingredients identified, path not isolated |

## A note on the credits

The opening roll at `$C0:9FB6` is the only plain text in the cartridge, and it
names **Yoshiharu Gotanda** as Total Programming and **Hiroya Hatsushiba** as
Sound Programming — the credits for, respectively, the engine documented in
[04](docs/04-snes-block-codec.md) and the driver documented in
[06](docs/06-snes-audio.md). Both left with Masaki Norimoto to found
**tri-Ace** immediately afterwards. The lineage that produced both the *Tales*
series and *Star Ocean* is legible in 735 bytes of ASCII.

## Licence

Documentation: [CC BY 4.0](LICENSE-DOCS). Tools: [MIT](LICENSE).

*Tales of Phantasia* is a trademark of BANDAI NAMCO Entertainment. This project
is unaffiliated with and unendorsed by Bandai Namco, Wolf Team, tri-Ace or
Nintendo.
