"""Draws ARCH's logo (a beige 80s computer with a green arch on its screen) and writes arch.ico, arch_discord.png and
discord_assets/arch.png. No extra packages: it's pixel art, typed out below.

Run from ARCH's folder:  python tools/make_logo.py            (or --preview out.png to only draw a 1024 preview)
"""
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COLORS = {".": (0, 0, 0, 0), "k": (12, 16, 13, 255), "G": (64, 224, 128, 255), "g": (34, 150, 84, 255),      # glass, phosphor, scanline
          "b": (206, 196, 168, 255), "w": (236, 229, 208, 255), "s": (150, 140, 114, 255), "o": (58, 52, 42, 255),   # beige plastic
          "r": (190, 70, 50, 255)}                                                                                 # power light

BIG = """
................................
................................
..oooooooooooooooooooooooooooo..
.owwwwwwwwwwwwwwwwwwwwwwwwwwwwo.
.owbbbbbbbbbbbbbbbbbbbbbbbbbbso.
.owbbbbbbbbbbbbbbbbbbbbbbbbbbso.
.owbbssssssssssssssssssssssbbso.
.owbbskkkkkkkkkkkkkkkkkkkkwbbso.
.owbbskkkkkkkkkkkkkkkkkkkkwbbso.
.owbbskkkkkkGGGGGGGGkkkkkkwbbso.
.owbbskkkkGGGGGGGGGGGGkkkkwbbso.
.owbbskkkGGGGGGGGGGGGGGkkkwbbso.
.owbbskkkGGGGkkkkkkGGGGkkkwbbso.
.owbbskkGGGGkkkkkkkkGGGGkkwbbso.
.owbbskkGGGkkkkkkkkkkGGGkkwbbso.
.owbbskkGGGkkkkkkkkkkGGGkkwbbso.
.owbbskkGGGkkGkkkkkkkGGGkkwbbso.
.owbbskkGGGkkkGkkkkkkGGGkkwbbso.
.owbbskkGGGkkGkkGGGkkGGGkkwbbso.
.owbbskkGGGkkkkkkkkkkGGGkkwbbso.
.owbbskkkkkkkkkkkkkkkkkkkkwbbso.
.owbbswwwwwwwwwwwwwwwwwwwwwbbso.
.owbbbbbbbbbbbbbbbbbbbbbbbbbbso.
.owbbrrbbbbbbbbbbbbbbossssobbso.
.owbbbbbbbbbbbbbbbbbbbbbbbbbbso.
.osssssssssssssssssssssssssssso.
..oooooooooooooooooooooooooooo..
......osbbbbbbbbbbbbbbbbso......
....oooooooooooooooooooooooo....
...owwwwwwwwwwwwwwwwwwwwwwwwo...
...osssssssssssssssssssssssso...
...oooooooooooooooooooooooooo...
"""

SMALL = """
.oooooooooooooo.
owwwwwwwwwwwwwwo
owbbbbbbbbbbbbso
owbkkkkkkkkkkbso
owbkkkGGGGkkkbso
owbkkGGGGGGkkbso
owbkGGkkkkGGkbso
owbkGGkkkkGGkbso
owbkGGkkkkGGkbso
owbkGGkGGkGGkbso
owbkkkkkkkkkkbso
owbbbbbbbbbbbbso
owrbbbbbbbbsbbso
.oooooooooooooo.
...ossssssssso..
..oooooooooooo..
"""


def write_png(path, w, h, rgba):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    if path:
        with open(path, "wb") as f:
            f.write(png)
    return png


def render(size):
    """The logo at any size, as RGBA. Whole multiples stay crisp pixels; in-between sizes are averaged down."""
    art = (SMALL if size in (16, 24, 48) else BIG).split()
    n = len(art)
    k = size // n if size % n == 0 else 2 * size // n            # 24 = 16 drawn at 48, then halved
    w = n * k
    rows = []
    for y in range(w):
        row = []
        for x in range(w):
            c = art[y // k][x // k]
            if c == "G" and size >= 128 and y % k >= k * 0.7:     # scanlines, once there's room for them
                c = "g"
            row.append(COLORS[c])
        rows.append(row)
    if w != size:
        f, out = w // size, bytearray()
        for y in range(size):
            for x in range(size):
                px = [rows[y * f + j][x * f + i] for j in range(f) for i in range(f)]
                a = sum(p[3] for p in px)
                out += bytes([sum(p[i] * p[3] for p in px) // a if a else 0 for i in range(3)] + [a // len(px)])
        return bytes(out)
    return b"".join(bytes(p) for row in rows for p in row)


def write_ico(path, sizes):
    images = [(s, write_png(None, s, s, render(s))) for s in sizes]
    head = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for s, png in images:
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(png), offset)
        blobs += png
        offset += len(png)
    with open(path, "wb") as f:
        f.write(head + entries + blobs)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        write_png(sys.argv[2], 1024, 1024, render(1024))
        sys.exit(0)
    write_ico(os.path.join(HERE, "arch.ico"), [16, 24, 32, 48, 64, 128, 256])
    big = render(1024)
    for p in ("arch_discord.png", os.path.join("discord_assets", "arch.png")):
        write_png(os.path.join(HERE, p), 1024, 1024, big)
    print("wrote arch.ico, arch_discord.png, discord_assets/arch.png")
