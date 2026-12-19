#!/usr/bin/env python3
"""Build the L2 MeshCat flash image and SD-card files for the Seeed Wio Tracker L2.

Downloads the pinned releases into dl/, checks each SHA-256, and writes:

  out/L2_MeshCat.factory.bin   the whole 16 MB flash, to be written at 0x0
  out/sd/firmware/*.bin        the apps, for /firmware on the SD card
  out/SHA256SUMS.txt

Needs Python 3.8 or newer and nothing else. To use a file you already have,
put it in dl/ under the name shown in the list below; it is still hash-checked
unless you pass --no-verify.

To add a firmware, see "Adding another firmware" in README.md.
"""
import hashlib
import struct
import sys
import urllib.request
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
DL = HERE / "dl"
OUT = HERE / "out"
TABLE_CSV = HERE / "partitions-l2-mesh.csv"
FLASH_SIZE = 16 * 1024 * 1024
RELEASE = "v0.1"

# The launcher release is one merged image: bootloader at 0x0, its own partition
# table at 0x8000, the launcher app at 0x10000. The bootloader and the app are
# used; the table is replaced by partitions-l2-mesh.csv.
LAUNCHER = {
    "file": "Launcher-3.1.0-seeedstudio-wio-tracker-l2.bin",
    "url": "https://github.com/bmorcelli/Launcher/releases/download/3.1.0/"
           "Launcher-seeedstudio-wio-tracker-l2.bin",
    "sha256": "54bc2cfc3c4624a7bfb96b046c14ff1a23fa3ca3a4047063a8d5ab571baffaaf",
}

# label   = partition name in the table, and the name on the launcher's app card
# sd_name = file name on the SD card. The launcher compares it with the record
#           written below to offer "Update <app>" for that file.
# file    = name of the download in dl/;  url, sha256 = where it comes from
APPS = [
    {
        "label": "Meshtastic",
        "sd_name": "Meshtastic-2.8.3.bin",
        "file": "firmware-seeed_wio_tracker_L2-tft-2.8.3.65961e2.bin",
        "url": "https://raw.githubusercontent.com/meshtastic/meshtastic.github.io/master/"
               "firmware-2.8.3.65961e2/firmware-seeed_wio_tracker_L2-tft-2.8.3.65961e2.bin",
        "sha256": "df8af3f19c07f86ae5219e27715047ce1191e50154951baec8e5cc90f409e291",
    },
    {
        "label": "MeshCore",
        "sd_name": "MeshCore-wadamesh-113.3.bin",
        "file": "wadamesh-tak-beta_113.3-wio-tracker-l2.bin",
        "url": "https://github.com/jade-on-mesh/wadamesh-tak/releases/download/"
               "tak-beta_113.3/wadamesh-wio-tracker-l2.bin",
        "sha256": "1ffaebad8a48ee135645fb5fc0a41301f24ac71b5b1821942edb472e7667b859",
    },
    {
        # Built from skickar/Ratspeak_WIO_TRACKER_L2_PRO, env wio_tracker_l2_launcher.
        "label": "Ratspeak",
        "sd_name": "Ratspeak-rsDeck.bin",
        "file": "Ratspeak-rsDeck.bin",
        "url": "https://github.com/RetiaLLC/L2_MeshCat/releases/download/"
               + RELEASE + "/Ratspeak-rsDeck.bin",
        "sha256": "2974ee17e452e571f73f3cba7b6416ac4ef48b379acd0bace7d2363b7aadd74b",
    },
]

# MeshCore mounts the first spiffs-type partition when there is no SD card. This
# one is written as an empty SPIFFS so that mount succeeds.
EMPTY_SPIFFS_LABEL = "mcfs"

TYPES = {"app": 0, "data": 1}
SUBTYPES = {
    0: {"factory": 0x00, "test": 0x20},
    1: {"ota": 0x00, "phy": 0x01, "nvs": 0x02, "coredump": 0x03, "nvs_keys": 0x04,
        "efuse": 0x05, "fat": 0x81, "spiffs": 0x82, "littlefs": 0x83},
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def fetch(item, verify=True):
    """Return the bytes of one input, downloading it into dl/ if it is not there."""
    path = DL / item["file"]
    if not path.exists():
        DL.mkdir(exist_ok=True)
        print("downloading", item["url"])
        req = urllib.request.Request(item["url"], headers={"User-Agent": "L2_MeshCat-build"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
        except Exception as e:
            sys.exit("could not download %s (%s)\nPut the file at %s and run again." % (item["url"], e, path))
        tmp = path.with_suffix(path.suffix + ".part")
        tmp.write_bytes(data)
        tmp.rename(path)
    data = path.read_bytes()
    got = sha256(data)
    if got != item["sha256"]:
        msg = "%s: SHA-256 is %s, expected %s" % (path.name, got, item["sha256"])
        if verify:
            sys.exit(msg + "\nDelete the file to download it again, or pass --no-verify to use it as it is.")
        print("WARNING:", msg)
    return data


def read_table():
    """partitions-l2-mesh.csv -> list of (name, type, subtype, offset, size)."""
    rows = []
    for line in TABLE_CSV.read_text().splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        name, typ, sub, off, size = [f.strip() for f in line.split(",")[:5]]
        t = TYPES[typ]
        if t == 0 and sub.startswith("ota_"):
            s = 0x10 + int(sub[4:])
        else:
            s = SUBTYPES[t][sub]
        rows.append((name, t, s, int(off, 0), int(size, 0)))
    end = 0x9000
    for name, _, _, off, size in sorted(rows, key=lambda r: r[3]):
        if off < end:
            sys.exit("partition %s overlaps what is before it" % name)
        end = off + size
    if end > FLASH_SIZE:
        sys.exit("the partition table does not fit in the flash")
    return rows


def table_image(rows):
    """The binary partition table that goes at 0x8000."""
    out = b""
    for name, t, s, off, size in rows:
        out += struct.pack("<2sBBII16sI", b"\xaa\x50", t, s, off, size, name.encode(), 0)
    out += b"\xeb\xeb" + b"\xff" * 14 + hashlib.md5(out).digest()
    return out.ljust(0xC00, b"\xff")


def nvs_crc(data):
    return zlib.crc32(data, 0xFFFFFFFF) & 0xFFFFFFFF


def nvs_entry(ns, typ, span, key, data8):
    body = bytes([ns, typ, span, 0xFF]) + b"\0\0\0\0" + key.encode().ljust(16, b"\0") + data8
    return body[:4] + struct.pack("<I", nvs_crc(body[:4] + body[8:])) + body[8:]


def nvs_image(size, namespace, strings):
    """An NVS partition holding one namespace of string values (one page is enough)."""
    entries = [nvs_entry(0, 0x01, 1, namespace, b"\x01" + b"\xff" * 7)]
    for key, value in strings:
        raw = value.encode() + b"\0"
        chunks = (len(raw) + 31) // 32
        head = struct.pack("<HHI", len(raw), 0xFFFF, nvs_crc(raw))
        entries.append(nvs_entry(1, 0x21, 1 + chunks, key, head))
        padded = raw.ljust(chunks * 32, b"\xff")
        entries += [padded[i:i + 32] for i in range(0, len(padded), 32)]
    if len(entries) > 126:
        sys.exit("too many app records for one NVS page")
    header = struct.pack("<II", 0xFFFFFFFE, 0) + b"\xfe" + b"\xff" * 19
    header += struct.pack("<I", nvs_crc(header[4:28]))
    bitmap = bytearray(b"\xff" * 32)
    for i in range(len(entries)):  # two bits per entry, 0b10 = written
        bitmap[i // 4] &= ~(1 << (i % 4 * 2)) & 0xFF
    page = header + bytes(bitmap) + b"".join(entries)
    return page.ljust(size, b"\xff")


def empty_spiffs(size, page=256, block=4096):
    """A formatted, empty SPIFFS as the ESP32 Arduino core lays it out."""
    blocks = size // block
    out = bytearray(b"\xff" * size)
    for i in range(blocks):
        magic = (0x20140529 ^ page ^ (blocks - i)) & 0xFFFF
        struct.pack_into("<H", out, i * block + page - 4, magic)
    return bytes(out)


def main():
    verify = "--no-verify" not in sys.argv[1:]
    rows = read_table()
    part = {name: (off, size) for name, _, _, off, size in rows}
    image = bytearray(b"\xff" * FLASH_SIZE)

    def put(offset, data, room, what):
        if len(data) > room:
            sys.exit("%s is %d bytes, more than the %d it has room for" % (what, len(data), room))
        image[offset:offset + len(data)] = data

    launcher = fetch(LAUNCHER, verify)
    put(0x0, launcher[:0x8000], 0x8000, "bootloader")
    put(0x8000, table_image(rows), 0x1000, "partition table")
    put(part["app0"][0], launcher[0x10000:], part["app0"][1], "launcher")

    records = [(a["label"], a["label"]) for a in APPS] + [("p_" + a["label"], a["sd_name"]) for a in APPS]
    put(part["nvs"][0], nvs_image(part["nvs"][1], "l_apps", records), part["nvs"][1], "app records")
    put(part[EMPTY_SPIFFS_LABEL][0], empty_spiffs(part[EMPTY_SPIFFS_LABEL][1]),
        part[EMPTY_SPIFFS_LABEL][1], EMPTY_SPIFFS_LABEL)

    sd = OUT / "sd" / "firmware"
    sd.mkdir(parents=True, exist_ok=True)
    sums = []
    for app in APPS:
        data = fetch(app, verify)
        if data[:1] != b"\xe9":
            sys.exit("%s does not look like an ESP32 app image" % app["file"])
        put(part[app["label"]][0], data, part[app["label"]][1], app["label"])
        (sd / app["sd_name"]).write_bytes(data)
        sums.append((sha256(data), "sd/firmware/" + app["sd_name"]))
        room = part[app["label"]][1]
        print("%-11s %5d KB used of %5d KB, %4d KB to spare" % (
            app["label"], len(data) // 1024, room // 1024, (room - len(data)) // 1024))
    free = FLASH_SIZE - 0x9000 - sum(size for _, _, _, _, size in rows)
    print("flash not assigned to any partition: %d KB" % (free // 1024))

    out = OUT / "L2_MeshCat.factory.bin"
    out.write_bytes(image)
    sums.insert(0, (sha256(image), out.name))
    (OUT / "SHA256SUMS.txt").write_text("".join("%s  %s\n" % s for s in sums))
    for digest, name in sums:
        print(digest, name)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
