# 06 — Audio: the SPC700 payload and the sample banks

Reports: [`snes-spc-boot.txt`](../reports/snes-spc-boot.txt),
[`snes-brr-regions.txt`](../reports/snes-brr-regions.txt)

Almost a fifth of this cartridge is audio, and the way it is arranged says a
lot about what the team was trying to do with a 1995 Super Famicom.

## The boot payload

The sound driver is not stored as SPC700 code you can point at. It is a packed
block at `$F3:BA66` (ROM `0x33BA66`) — type `$83`, 10,982 bytes in, 14,551 out —
that inflates into WRAM and is then streamed through the APU I/O ports by the
IPL uploader at `$00:F120` ([03](03-snes-boot.md)).

The inflated image is a plain transfer list: `u16 length`, `u16 target
address`, then that many bytes, repeated until a length of zero whose address
word is the entry point.
[`tools/spc_boot.py`](../tools/spc_boot.py) decodes it:

```
# idx  length  APU addr      entropy  note
   0      97   $0180-$01E0    2.75
   1   14078   $0840-$3F3D    6.94
   2     360   $4000-$4167    5.73
  --       -   $0840          entry point, end of list

3 chunks, 14535 bytes of APU RAM written, 14551 bytes of the image consumed
```

Every byte is accounted for: three chunks, four header words, and nothing left
over.

* **`$0180-$01E0`** is a 97-byte table whose first bytes are
  `00 19 32 4A 62 79 8E A2 B5 C6 D5 E2 ED F5 FB FF FF FB F5 ED …` — a
  quarter-sine at 8-bit resolution, mirrored. A vibrato/tremolo LFO table.
* **`$0840-$3F3D`** is the driver itself, 13.7 KiB of SPC700 code and tables.
  A 14 KiB driver is large for the platform; it leaves about 48 KiB of the
  chip's 64 KiB RAM for samples and echo buffer.
* **`$4000-$4167`** is 360 bytes, exactly 90 four-byte entries — the shape of a
  DSP source directory (start and loop pointer per sample), pre-loaded before
  any sample is uploaded.

The driver contains no ASCII whatsoever, so it carries no signature that would
identify it as an off-the-shelf engine. The credit roll names
**HIROYA HATSUSHIBA** as sound programmer ([07](07-snes-text.md)).

## Talking to the driver

The CPU side is 20 lines of code, at `$C0:1F54`, and it is used 102 times
across the image. One command byte plus three argument bytes, with a single
bit-7 toggle in `APUIO0` as the handshake; the full listing is in
[03](03-snes-boot.md). Port usage across the whole cartridge:

| Port | Accesses |
|---|---|
| `$2140` APUIO0 | 81 |
| `$2141` APUIO1 | 32 |
| `$2142` APUIO2 | 55 |
| `$2143` APUIO3 | 20 |

`APUIO0` dominates because it carries both the handshake and the command byte,
and because the boot uploader and the poll loops all touch it.

## The sample banks

[`tools/brr_scan.py`](../tools/brr_scan.py) walks the image looking for chains
of nine-byte BRR blocks whose headers are plausible (shift ≤ 12) and whose end
flags land where a sample would end. Requiring at least 200 consecutive blocks:

```
138 regions, 1,208,295 bytes — 19.2% of the cartridge
```

Merging regions separated by less than 512 bytes gives the picture:

| Span | Bytes |
|---|---|
| `0x210000-0x25FCE1` | 326,881 |
| `0x260000-0x27FFE6` | 131,046 |
| `0x310000-0x32DA40` | 121,408 |
| `0x33E55E-0x35DE03` | 129,189 |
| `0x35E220-0x3823DC` | 147,900 |
| …plus 45 smaller spans | |

The detection is not a guess. Decoding the candidate regions through a real
BRR decoder produces bounded, smooth waveforms — mean absolute sample-to-sample
delta of about 4% of the dynamic range at `0x210000` and `0x230009`, with peaks
around 11,000–14,000 — whereas running the same decoder over the code at
`0x000000` clips to ±32768 within a handful of blocks. That difference is what
audio looks like versus what noise looks like.

Two boundary facts corroborate the layout. The BRR run that ends at
`0x33BA66` ends *exactly* where the packed sound-driver block begins. And of
the 1089 packed blocks in the cartridge, only four fall inside a detected BRR
span — raw samples and packed data interleave cleanly rather than overlapping.

## What sits between the samples

Banks `$E8`–`$EC` break the pattern: instead of BRR they hold a chain of 100
small packed blocks, indexed by the three-byte directory at `$E8:0000`
([05](05-snes-resources.md)). 402 KiB unpacked, individual entries from 189
bytes to about 7 KB, sitting in the middle of the audio region. That is the
profile of a **sequence bank** — one packed music or sound-effect script per
entry — which would put roughly 100 addressable sound units against a sample
pool of about 1.2 MB.

**Open.** *Tales of Phantasia* is remembered for two things its sound hardware
was not supposed to do: a fully sung opening theme and spoken lines in battle.
Both require feeding the APU far more sample data than its 64 KiB of RAM can
hold, i.e. streaming BRR from cartridge to sound chip through the four I/O
ports while the music plays. The ingredients are all visible — 1.2 MB of raw
BRR, a 14 KiB driver with room for a streaming buffer, and a command port that
is written 188 times across the image — but the specific streaming path has not
been isolated in this pass. See [99](99-open-questions.md).
