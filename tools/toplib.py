"""Shared helpers for the Tales of Phantasia (SNES / GBA) analysis tools.

Nothing here embeds game data: every routine takes a path to a ROM image that
the user supplies themselves.
"""
import os
import sys
import math

SNES_ENV = "TOP_SNES"
GBA_ENV = "TOP_GBA"


def rom_path(env, argv_index=1, argv=None):
    """Resolve a ROM path from argv[argv_index] or an environment variable."""
    argv = sys.argv if argv is None else argv
    if len(argv) > argv_index:
        return argv[argv_index]
    p = os.environ.get(env)
    if not p:
        sys.exit("usage: %s <rom>   (or set %s)" % (os.path.basename(argv[0]), env))
    return p


def load(path):
    with open(path, "rb") as fh:
        data = fh.read()
    # Strip a 512-byte copier header if one is present.
    if len(data) % 1024 == 512:
        data = data[512:]
    return data


def entropy(buf):
    if not buf:
        return 0.0
    hist = [0] * 256
    for b in buf:
        hist[b] += 1
    n = len(buf)
    e = 0.0
    for c in hist:
        if c:
            p = c / n
            e -= p * math.log2(p)
    return e


def hexdump(buf, base=0, width=16):
    out = []
    for i in range(0, len(buf), width):
        chunk = buf[i:i + width]
        hx = " ".join("%02x" % b for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        out.append("%08X  %-*s  %s" % (base + i, width * 3 - 1, hx, asc))
    return "\n".join(out)
