#!/usr/bin/env python3
"""Scan a ROM for runs of printable ASCII (and optionally Shift-JIS) text.

Console ROMs of this era rarely store readable ASCII except in developer
leftovers, so a plain ASCII sweep is a cheap way to surface them.
"""
import sys
import os
import re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toplib import rom_path, load, SNES_ENV


def main():
    path = rom_path(SNES_ENV)
    minlen = int(os.environ.get("TOP_MINLEN") or "6")
    d = load(path)
    pat = re.compile(rb"[\x20-\x7e]{%d,}" % minlen)
    for m in pat.finditer(d):
        s = m.group().decode("ascii")
        # Drop runs that are almost certainly incidental opcode soup.
        alnum = sum(1 for c in s if c.isalnum())
        if alnum < len(s) * 0.5:
            continue
        print("0x%06X  %s" % (m.start(), s))


if __name__ == "__main__":
    main()
