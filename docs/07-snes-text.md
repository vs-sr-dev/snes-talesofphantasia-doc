# 07 — Text: the credit roll decoded, the script still closed

Report: [`reports/snes-credits.txt`](../reports/snes-credits.txt)
Tool: [`tools/credits.py`](../tools/credits.py)

## The one piece of plain text in the cartridge

Sweep the whole 6 MiB for printable ASCII and, apart from the two header
slots, exactly one region comes back: `$C0:9FB6-$C0:A294`, 735 bytes, holding
the opening credit roll. Everything else the player reads is Japanese in a
private encoding.

That makes the credits a useful specimen: a complete, small, fully decodable
subsystem, and — as it happens — the most historically interesting bytes in the
cartridge.

## Format

**Status: verified.** All 22 records parse with no inconsistency.

A NUL-terminated array of 16-bit bank-local pointers at `$C0:9F88` gives the
*display* order. Each pointer targets a two-line record:

```
+0   u8    width  = max(len(line1), len(line2))
+1   u8    len(line1)
+2         line1, NUL terminated
..   u8    len(line2)
..         line2, NUL terminated
```

The leading `width` byte is a centring hint: both lines of a credit are
centred on the wider of the two, so the pair reads as a block rather than as
two independently centred strings. In all 22 records `width` is exactly
`max(len1, len2)`, which is the check `tools/credits.py` flags on if it ever
fails.

Note that the storage order and the display order differ. The staff records
are stored first (`$9FB6` onward) but the pointer table lists the voice cast
first, so the roll opens on the actors and closes on the director.

## Rendering

`$C0:9930` is the routine that turns a character into a glyph address:

```
C0:9930  PHB
C0:9931  LDX $070A          ; cursor into the current string
C0:9934  PHK / PLB          ; DB = $C0
C0:9936  LDA $0000,X        ; fetch the character
C0:9939  PLB
C0:993A  AND #$00FF
C0:993D  ASL / ASL / ASL    ; x8
C0:9941  ADC #$0100         ; + font base
C0:9944  STA $0702
C0:9947  LDA #$0008 / STA $0704
C0:994D  INX / STX $070A / INC $070C
```

`char * 8 + $0100` is a **VRAM word address**, and 8 words is 16 bytes — one
2bpp 8×8 tile. So the credit font is a 2bpp tileset already resident in VRAM
at word address `$0100`, indexed **directly by ASCII code**, which is precisely
why the strings are stored as ASCII rather than in the game's own encoding.
`$070C` is a state counter driving an eight-entry jump table at `$C0:9920`
(`$9930, $9955, $9977, $9998, $99C4, $99D7, $99F9, $9A1A`) — fetch a glyph,
scroll it in two VRAM words at a time, hold, scroll out, advance.

## What the credits say

| | |
|---|---|
| Game Design | MASAKI NORIMOTO |
| **Total Programming** | **YOSHIHARU GOTANDA** |
| Expression Programming | SHIGERU UEKI |
| Graphic Design | YOSHIAKI INAGAKI, MARI KIMURA, YASUYUKI SAWADAISHI, TAKESHI YABE, YUMIKO NISHITANI |
| **Sound Programming** | **HIROYA HATSUSHIBA** |
| Music Composition | MOTOI SAKURABA, SHINJI TAMURA, RYOTA FURUYA |
| Director | EIJI KIKUCHI |
| Character Design | KOHSUKE FUJISHIMA |
| Starring | TAKESHI KUSAO, SATOMI KOHROGI |
| Co-starring | MIKA KANAI, KAZUHIKO INOUE, KANETO SHIOZAWA |
| Theme Song Lyrics / Composition / Singer | SHOKO FUJIBAYASHI / TOSHIYUKI SEKIGUCHI / YUKARI YOSHIDA |

The two bolded names are the reason this table is worth reading. **Yoshiharu
Gotanda** holds the Total Programming credit — the engine documented in
[03](03-snes-boot.md) and [04](04-snes-block-codec.md) — and **Hiroya
Hatsushiba** the Sound Programming credit, for the driver in
[06](06-snes-audio.md). Together with Masaki Norimoto they left Wolf Team
during this project's tail end and founded **tri-Ace**, whose first game —
*Star Ocean*, 1996 — is the other famously oversized Super Famicom cartridge.
The Namco/Wolf Team split that produced both the *Tales* series and the *Star
Ocean* series is legible in 735 bytes of ASCII at `$C0:9FB6`.

## The Japanese script: open

None of the following is settled, and this document does not pretend
otherwise.

What is known:

* The dialogue is not in the cartridge as plain Shift-JIS; a Shift-JIS sweep
  finds nothing coherent.
* The script must be inside packed blocks. Decompressing all 1089 blocks and
  classifying them statistically produces plenty of low-entropy candidates, but
  none with the signature of prose in a fixed 1- or 2-byte encoding.
* A search for a fixed-pitch Japanese glyph bank did not converge either. The
  most direct detector — for 12×12 1bpp glyphs stored as twelve two-byte rows
  with a blank right margin — finds exactly one candidate in the whole image,
  at `0x0EF900`, inside a BRR span, i.e. almost certainly a coincidence.

The likeliest reading is that the kanji font is itself stored packed (so it is
invisible to any scan of the raw image) and that the script uses a
dictionary or two-byte encoding whose statistics do not survive compression.
Finding the text-drawing routine — the Japanese counterpart of `$C0:9930` — is
the obvious next move, and would hand over the font address, the glyph
geometry and the control-code set in one go. See [99](99-open-questions.md).
