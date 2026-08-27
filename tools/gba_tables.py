#!/usr/bin/env python3
"""Find the asset directories and the sound-driver song table in a GBA ROM.

Two independent scans:

* **pointer arrays** — runs of ascending 32-bit values inside the cartridge
  window `0x08000000`..`0x08000000+size`.  Each run is then checked against the
  BIOS compression formats, because a directory whose every entry starts a
  valid LZ77 or RLE stream is not a coincidence.

* **the MusicPlayer2000 song table** — an array of 8-byte entries whose first
  word points at a song header shaped `u8 tracks, u8 blocks, u8 priority,
  u8 reverb, u32 voicegroup` followed by one ROM pointer per track.  This is
  the signature of Nintendo's standard GBA sound driver (M4A, "Sappy").

Usage:  gba_tables.py <rom> [--min-entries 16]
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, GBA_ENV
from gba_compress import lz77_decode

BASE = 0x08000000


def rom_ptr(d, o):
    if o + 4 > len(d):
        return None
    v = int.from_bytes(d[o:o + 4], "little")
    return v - BASE if BASE <= v < BASE + len(d) else None


def pointer_arrays(d, minentries=16):
    runs = []
    cur = []
    prev = None
    for i in range(0, len(d) - 4, 4):
        v = int.from_bytes(d[i:i + 4], "little")
        if BASE <= v < BASE + len(d):
            if prev is not None and v >= prev:
                cur.append((i, v - BASE))
            else:
                if len(cur) >= minentries:
                    runs.append(cur)
                cur = [(i, v - BASE)]
            prev = v
        else:
            if len(cur) >= minentries:
                runs.append(cur)
            cur = []
            prev = None
    if len(cur) >= minentries:
        runs.append(cur)
    return runs


def classify(d, run):
    kinds = {}
    lz = 0
    for _, t in run:
        b = d[t] if t < len(d) else -1
        kinds[b] = kinds.get(b, 0) + 1
        if b in (0x10, 0x11):
            try:
                out, _ = lz77_decode(d, t)
                lz += 1
            except ValueError:
                pass
    return kinds, lz


def song_header(d, o):
    if o is None or o + 8 > len(d):
        return None
    tracks = d[o]
    if not (1 <= tracks <= 16):
        return None
    if rom_ptr(d, o + 4) is None:
        return None
    for t in range(tracks):
        if rom_ptr(d, o + 8 + t * 4) is None:
            return None
    return (tracks, d[o + 1], d[o + 2], d[o + 3], rom_ptr(d, o + 4))


def find_song_table(d, minentries=16):
    best = None
    for base in range(0, len(d) - 64, 4):
        n = 0
        while True:
            p = rom_ptr(d, base + n * 8)
            if p is None or song_header(d, p) is None:
                break
            n += 1
            if n > 4000:
                break
        if n >= minentries and (best is None or n > best[1]):
            best = (base, n)
    return best


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else rom_path(GBA_ENV)
    d = load(path)
    minentries = 16
    if "--min-entries" in sys.argv:
        minentries = int(sys.argv[sys.argv.index("--min-entries") + 1], 0)

    runs = pointer_arrays(d, minentries)
    runs.sort(key=len, reverse=True)
    print("# ascending ROM-pointer arrays of at least %d entries : %d found\n"
          % (minentries, len(runs)))
    print("# table      entries  first target  last target   entry first bytes")
    for r in runs[:25]:
        kinds, lz = classify(d, r)
        top = sorted(kinds.items(), key=lambda x: -x[1])[:3]
        desc = "  ".join("$%02X x%d" % (k, c) for k, c in top)
        note = "   (%d/%d decode as LZ77)" % (lz, len(r)) if lz else ""
        print("0x%06X   %5d    0x%06X      0x%06X    %s%s"
              % (r[0][0], len(r), r[0][1], r[-1][1], desc, note))

    print("\n# MusicPlayer2000 (M4A) song table")
    best = find_song_table(d, minentries)
    if not best:
        print("  none found")
        return
    base, n = best
    print("  table at 0x%06X, %d entries, spanning 0x%06X-0x%06X\n"
          % (base, n, base, base + n * 8 - 1))
    print("  # song  header     tracks blocks prio reverb  voicegroup")
    for k in range(min(n, 12)):
        p = rom_ptr(d, base + k * 8)
        h = song_header(d, p)
        print("    %3d   0x%06X   %4d %6d %5d %6d   0x%06X"
              % (k, p, h[0], h[1], h[2], h[3], h[4]))
    if n > 12:
        print("    ... %d more" % (n - 12))
    vgs = sorted({song_header(d, rom_ptr(d, base + k * 8))[4] for k in range(n)})
    print("\n  distinct voicegroups: %s"
          % ", ".join("0x%06X" % v for v in vgs))


if __name__ == "__main__":
    main()
