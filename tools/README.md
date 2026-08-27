# Tools

Plain Python 3, no dependencies, no bundled game data. Each script takes a ROM
path as its first argument, or reads it from `TOP_SNES` / `TOP_GBA`.

```sh
export TOP_SNES="/path/to/Tales of Phantasia (Japan).sfc"
export TOP_GBA="/path/to/Tales of Phantasia (Japan).gba"
```

A 512-byte copier header, if present, is stripped automatically.

| Script | What it does |
|---|---|
| `toplib.py` | shared helpers: ROM loading, entropy, hexdump |
| `snes_header.py` | decodes every SNES header slot, recomputes the checksum |
| `rom_map.py` | block-entropy content map (`TOP_BLOCK` sets the block size) |
| `dis65816.py` | small 65816 disassembler with SNES register annotations |
| `top_lzss.py` | the cartridge's own block codec: decode one block, or `--scan` the image |
| `res_calls.py` | recovers the resource list from the decompressor call sites |
| `dir_scan.py` | finds **sparse** directories of packed blocks — runs of long addresses that decode, with `$00:0000` allowed as an unassigned slot |
| `spc_boot.py` | decodes the SPC700 boot payload into its transfer list; `--dump-dir` writes the chunks |
| `brr_scan.py` | locates BRR sample regions by header-chain plausibility |
| `credits.py` | decodes the credit-roll pointer table and its two-line records |
| `tileview.py` | renders 1/2/4bpp tiles as terminal art; `--find-font` scores glyph-like windows |
| `strfind.py` | raw printable-ASCII sweep (`TOP_MINLEN` sets the threshold) |
| `leftovers.py` | `NOP` sleds, filler runs, duplicated banks, word-like ASCII |
| `gba_header.py` | GBA cartridge header(s), logo, complement, entry chain |
| `gba_compress.py` | BIOS LZ77/RLE survey and stream census |
| `gba_tables.py` | ROM-pointer directories and the MusicPlayer2000 song table |
| `rom_common.py` | byte-identical runs shared by two images, trivia filtered out |

## Regenerating everything in `reports/`

```sh
python tools/snes_header.py  "$TOP_SNES" > reports/snes-header.txt
python tools/rom_map.py      "$TOP_SNES" > reports/snes-rom-map.txt
python tools/top_lzss.py     "$TOP_SNES" --scan > reports/snes-block-scan.txt
python tools/res_calls.py    "$TOP_SNES" > reports/snes-resource-calls.txt
python tools/dir_scan.py     "$TOP_SNES" --min 5 --verbose > reports/snes-directories.txt
python tools/spc_boot.py     "$TOP_SNES" > reports/snes-spc-boot.txt
python tools/brr_scan.py     "$TOP_SNES" --min 200 > reports/snes-brr-regions.txt
python tools/credits.py      "$TOP_SNES" > reports/snes-credits.txt
python tools/leftovers.py    "$TOP_SNES" > reports/snes-leftovers.txt

python tools/gba_header.py   "$TOP_GBA"  > reports/gba-header.txt
TOP_BLOCK=0x10000 python tools/rom_map.py "$TOP_GBA" > reports/gba-rom-map.txt
python tools/gba_compress.py "$TOP_GBA" --list > reports/gba-compression.txt
python tools/gba_tables.py   "$TOP_GBA"  > reports/gba-tables.txt
python tools/leftovers.py    "$TOP_GBA"  > reports/gba-leftovers.txt

python tools/rom_common.py   "$TOP_SNES" "$TOP_GBA" > reports/snes-gba-common.txt
```

`dir_scan.py` and `gba_tables.py` are the slow ones — a few minutes each, since
they try to decode a very large number of candidates.

On Windows, set `PYTHONIOENCODING=utf-8` first; several reports contain
non-ASCII characters that the default console codepage cannot encode.
