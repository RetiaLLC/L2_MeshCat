#!/usr/bin/env python3
"""Print the partition table of a flash image and what each app partition holds.

usage: inspect_image.py IMAGE

IMAGE is a whole-flash image that starts at 0x0, such as
out/L2_MeshCat.factory.bin or a backup read with esptool.
"""
import struct
import sys

TYPE = {0: "app", 1: "data"}


def app_info(d, o):
    """Project name, version and build date from an ESP32 app image at offset o."""
    if o >= len(d) or d[o] != 0xE9:
        return None
    desc = d[o + 32:o + 32 + 256]  # the app description sits at the start of the first segment
    magic, _, _, _, ver, proj, tm, date, idf = struct.unpack("<IIII32s32s16s16s32s", desc[:144])
    if magic != 0xABCD5432:
        return None
    z = lambda b: b.split(b"\0")[0].decode(errors="replace")
    return "%s %s, built %s, IDF %s" % (z(proj), z(ver), z(date), z(idf))


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    d = open(sys.argv[1], "rb").read()
    for i in range(0, 0xC00, 32):
        e = d[0x8000 + i:0x8000 + i + 32]
        if e[:2] != b"\xaa\x50":
            break
        t, sub, off, size = struct.unpack("<BBII", e[2:12])
        name = e[12:28].split(b"\0")[0].decode()
        line = "%-11s %-4s sub=0x%02x  0x%06x  %5d KB" % (name, TYPE.get(t, t), sub, off, size // 1024)
        if t == 0:
            line += "  " + (app_info(d, off) or "no app image")
        print(line)


if __name__ == "__main__":
    main()
