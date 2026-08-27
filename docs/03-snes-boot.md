# 03 — Boot: from the reset vector to the sound chip

Full listings: [`reports/snes-boot-disasm.txt`](../reports/snes-boot-disasm.txt)
Reproduce with `python tools/dis65816.py <rom> 0xF01A 130 --pc=F01A --bank=00`.

The boot path is short and unusually readable. Four routines, all inside the
duplicated 4 KiB page described in [02](02-snes-cartridge.md).

## `$00:F01A` — reset

```
F01A  SEP #$20 / SEI / CLD / CLC / XCE      leave emulation mode
F020  LDA #$00 / PHA / PLB                  DB = $00
F024  STZ $420C / STZ $420B / STZ $4200     HDMA off, DMA off, NMI/IRQ off
F02D  LDA #$80 / STA $2100                  forced blank
F032  REP #$30 / LDA #$01FF / TCS           stack at $01FF
F038  LDA #$2100 / TCD                      *** direct page = $2100 ***
F03C  SEP #$20
F03E  STZ $01 ... STZ $2E                   clears PPU registers $2101-$212E
F0B0  LDA #$30 / STA $30                    CGWSEL  = $30
F0B6  LDA #$E0 / STA $32                    COLDATA = $E0  (fixed colour black)
F0BC  REP #$20 / LDA #$4200 / TCD           *** direct page = $4200 ***
F0C2  SEP #$20 / STZ $00 ... STZ $0D        clears $4200-$420D
F0DC  LDA #$01 / STA $0D                    MEMSEL = 1  -> FastROM enabled
F0E0  REP #$20 / LDA #$0106 / STA $4209     H/V timer target = line $0106
F0E8  LDA #$0000 / TCD                      direct page back to $0000
F0EC  JML $C0BF73
```

Two details are worth pulling out.

**The direct-page trick.** Setting `D` to `$2100` turns every PPU register
into a two-byte direct-page access; the register clear that follows is 79
instructions of `STZ $xx` instead of 79 three-byte absolute stores. Then `D`
moves to `$4200` to do the same for the CPU-side registers. It is a
period-typical way to save a few hundred bytes in a boot routine, and it makes
the listing hard to read unless you keep the current `D` in mind — several
apparent duplicates (`STZ $0D` twice, `STZ $1E` then `STA $1E`) are writes to
the PPU's write-twice registers, not mistakes.

**FastROM is switched on here**, at `$4200+$0D` = `MEMSEL`, consistent with the
`$35` map-mode byte in the header.

## `$00:F0F0` — bring the APU up

```
F0F0  PHP / SEP #$20 / PHB
F0F4  LDX #$0000                    destination offset
F0F7  LDA #$7F / PHA / PLB          destination bank = $7F  (WRAM)
F0FB  LDY #$BA66                    source offset
F0FE  LDA #$F3                      source bank
F100  JSL $C7F4CF                   decompress  ->  $7F:0000
F104  PLB
F105  STZ $34
F107  LDX #$0000 / STX $00          $00/$01 = $0000
F10C  LDA #$7F   / STA $02          $02     = $7F     -> long pointer $7F:0000
F110  JSR $F120                     upload it to the SPC700
F113  LDA #$00 / STA $2140          clear APUIO0
F118  LDY #$0000 / dey / bne        settling delay
F11E  PLP / RTL
```

So the sound driver is not stored as plain SPC700 code: it is a packed block
at `$F3:BA66` (ROM `0x33BA66`), inflated into WRAM and uploaded from there.
The calling convention of the decompressor is visible in full here — source in
`A:Y`, destination in `DB:X` — and it is the same at all 99 call sites
([05](05-snes-resources.md)).

## `$00:F120` — the IPL upload loop

This is the standard Nintendo boot protocol, implemented compactly:

```
F120  PHP / REP #$30 / LDY #$0000
F126  LDA #$BBAA
F129  CMP $2140 / BNE $F129        wait for the IPL's "ready" ($AA,$BB)
F12E  SEP #$20 / LDA #$CC          first block uses the $CC kick value
F132  BRA $F15A                    ... jump into the middle of the loop
```

The body reads the transfer list through `[$00],Y`, i.e. from the WRAM buffer
the previous routine filled, one `u16` length and one `u16` address per chunk,
then streams the bytes through `APUIO0`/`APUIO1` with the usual handshake.
A length of zero ends the list and the accompanying address word is the entry
point handed to the IPL. What that list actually contains is decoded in
[06](06-snes-audio.md).

## `$C0:BF73` — second stage

```
C0:BF73  SEP #$20 / SEI / LDA #$00 / PHA / PLB
C0:BF7A  STZ $4200 / STZ $420B / STZ $420C
C0:BF83  JSL $00F0F0                     ... boot the APU
C0:BF87  SEI / STZ $02 / STZ $04
C0:BF8C  LDA #$00 / JSL $C01FB7
C0:BF92  CLI
C0:BF93  LDA #$00 / STA $36
C0:BF97  LDA #$0B / JSL $C01F54
C0:BF9D  STZ $04 / STZ $02
C0:BFA1  LDA #$01 / JSL $C01FB7
C0:BFA7  LDA #$07 / JSL $C01F54
C0:BFAD  LDA #$01 / STA $4200            NMI on (joypad auto-read off)
C0:BFB2  JSL $C9D952
C0:BFB6  NOP x30                         <-- see docs/08
C0:BFD4  LDA $4212 / BIT #$01 ...        main loop begins
```

All three subroutines called here are engine primitives that turn up
everywhere in the image, and all three are short enough to read in full:

| Routine | Call sites | What it does |
|---|---|---|
| `$C0:1F54` | 102 | send one command to the SPC700 |
| `$C0:1FB7` | 24 | run the caller-side sound service |
| `$C9:D952` | 151 | wait for the start of vertical blank |

`$C9:D952` polls `HVBJOY` until bit 7 goes low and then high — a plain vblank
barrier, and by call count the single most-used helper in the game.

`$C0:1F54` is the command port protocol, and it is worth spelling out because
everything the game says to its sound driver goes through it:

```
1F54  JSR $1F58 / RTL
1F58  PHP / SEP #$20
1F5B  STA $35                    A = command byte, parked in $35
1F5D  SEI
1F5E  LDA $002140                read APUIO0 twice and require the same
1F62  CMP $002140                value, to reject a mid-update read
1F66  BNE $1F5D
1F68  EOR $34                    $34 holds our side of the handshake toggle
1F6A  BPL $1F8C                  driver has not acknowledged yet -> spin
1F6C  LDA $36 / STA $002141      three argument bytes
1F72  LDA $37 / STA $002142
1F78  LDA $38 / STA $002143
1F7E  LDA $34 / EOR #$80 / STA $34     flip bit 7 of the toggle
1F84  ORA $35 / STA $002140      command | toggle -> APUIO0
1F8A  PLP / RTS
1F8C  CLI / NOP / NOP / NOP / BRA $1F5D
```

One command byte, three argument bytes, and a single bit-7 toggle carried in
`APUIO0` for flow control. The three `NOP`s in the retry path at `$1F8D` are
another of the small leftovers collected in [08](08-snes-leftovers.md), along
with the thirty `NOP`s that sit immediately before the main loop above.
