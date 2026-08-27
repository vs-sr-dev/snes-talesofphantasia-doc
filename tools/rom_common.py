#!/usr/bin/env python3
"""Find byte-identical runs shared by two ROM images.

Used here to ask whether the GBA build of Tales of Phantasia reuses any data
from the SNES cartridge.  Runs made of a single repeated value (zero fill, $FF
fill, a flat run) are reported separately, because two unrelated images will
always share plenty of those.

Usage:  rom_common.py <rom-a> <rom-b> [--min 32] [--all]
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import load, entropy


def common_runs(a, b, window=32, stride=4):
    idx = {}
    for i in range(0, len(a) - window, stride):
        idx.setdefault(a[i:i + window], i)
    hits = []
    i = 0
    while i < len(b) - window:
        j = idx.get(b[i:i + window])
        if j is None:
            i += 1
            continue
        pa, pb = j, i
        while pa > 0 and pb > 0 and a[pa - 1] == b[pb - 1]:
            pa -= 1
            pb -= 1
        ea, eb = j + window, i + window
        while ea < len(a) and eb < len(b) and a[ea] == b[eb]:
            ea += 1
            eb += 1
        hits.append((pb, pa, eb - pb))
        i = eb
    return hits


def main():
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(args) < 2:
        sys.exit("usage: rom_common.py <rom-a> <rom-b> [--min N] [--all]")
    a = load(args[0])
    b = load(args[1])
    window = 32
    if "--min" in sys.argv:
        window = int(sys.argv[sys.argv.index("--min") + 1], 0)
    hits = common_runs(a, b, window)
    print("# %s  vs  %s" % (os.path.basename(args[0]), os.path.basename(args[1])))
    print("# byte-identical runs of at least %d bytes\n" % window)
    sig = []
    triv = 0
    trivb = 0
    for pb, pa, length in hits:
        chunk = b[pb:pb + length]
        if entropy(chunk) < 1.5 or len(set(chunk)) <= 4:
            triv += 1
            trivb += length
        else:
            sig.append((pb, pa, length, entropy(chunk)))
    sig.sort(key=lambda x: -x[2])
    print("# b-offset   a-offset   length  entropy")
    for pb, pa, length, e in (sig if "--all" in sys.argv else sig[:40]):
        print("0x%06X   0x%06X   %6d   %5.2f" % (pb, pa, length, e))
    print("\n# %d runs total, %d bytes" % (len(hits), sum(h[2] for h in hits)))
    print("# %d trivial (flat fill / few distinct values), %d bytes" % (triv, trivb))
    print("# %d non-trivial, %d bytes  = %.4f%% of %s"
          % (len(sig), sum(s[2] for s in sig),
             100.0 * sum(s[2] for s in sig) / len(b), os.path.basename(args[1])))


if __name__ == "__main__":
    main()
