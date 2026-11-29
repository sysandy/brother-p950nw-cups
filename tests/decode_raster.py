#!/usr/bin/python3
"""
Decode a P-touch (PT-P900 series) raster job and print its commands.
With an output prefix, each page is also saved as PNG so you can see
exactly what would be printed (tape runs top to bottom, un-mirrored).

  python3 -I tests/decode_raster.py job.bin [out-prefix]
"""
import struct
import sys

from PIL import Image

BYTES_PER_ROW = 70          # 560-pin head

data = open(sys.argv[1], "rb").read()
prefix = sys.argv[2] if len(sys.argv) > 2 else None
i, page, rows, compressed = 0, 0, [], False


def unpackbits(b):
    out, j = bytearray(), 0
    while j < len(b):
        n = b[j]; j += 1
        if n < 128:
            out += b[j:j + n + 1]; j += n + 1
        elif n > 128:
            out += bytes([b[j]]) * (257 - n); j += 1
    return bytes(out)


def say(s):
    print("  %6d  %s" % (i, s))


while i < len(data):
    b = data[i]
    if b == 0x00:
        n = 0
        while i + n < len(data) and data[i + n] == 0:
            n += 1
        say("invalidate x%d" % n); i += n
    elif data[i:i + 2] == b"\x1B\x40":
        say("ESC @ initialise"); i += 2
    elif data[i:i + 3] == b"\x1B\x69\x61":
        say("ESC i a mode=%d" % data[i + 3]); i += 4
    elif data[i:i + 3] == b"\x1B\x69\x53":
        say("ESC i S status request"); i += 3
    elif data[i:i + 3] == b"\x1B\x69\x7A":
        f, mt, mw, ml = data[i + 3:i + 7]
        (nrows,) = struct.unpack("<L", data[i + 7:i + 11])
        say("ESC i z flags=%02x type=%02x width=%dmm length=%dmm rows=%d n9=%d n10=%d"
            % (f, mt, mw, ml, nrows, data[i + 11], data[i + 12])); i += 13
    elif data[i:i + 3] == b"\x1B\x69\x4D":
        say("ESC i M mode=%02x (autocut=%d mirror=%d)" % (data[i + 3], data[i + 3] >> 6 & 1, data[i + 3] >> 7)); i += 4
    elif data[i:i + 3] == b"\x1B\x69\x41":
        say("ESC i A cut every %d" % data[i + 3]); i += 4
    elif data[i:i + 3] == b"\x1B\x69\x4B":
        k = data[i + 3]
        say("ESC i K advanced=%02x (halfcut=%d nochain=%d special=%d hires=%d nobufclear=%d)"
            % (k, k >> 2 & 1, k >> 3 & 1, k >> 4 & 1, k >> 6 & 1, k >> 7)); i += 4
    elif data[i:i + 3] == b"\x1B\x69\x64":
        say("ESC i d margin=%d dots" % struct.unpack("<H", data[i + 3:i + 5])); i += 5
    elif b == 0x4D:
        compressed = bool(data[i + 1] & 0x02)
        say("M compression=%s" % ("packbits" if compressed else "off")); i += 2
    elif b in (0x47, 0x5A, 0x67):
        start, ng, nz = i, 0, 0
        while i < len(data) and data[i] in (0x47, 0x5A, 0x67):
            if data[i] == 0x5A:
                rows.append(bytes(BYTES_PER_ROW)); nz += 1; i += 1; continue
            if data[i] == 0x47:
                (n,) = struct.unpack("<H", data[i + 1:i + 3]); raw = data[i + 3:i + 3 + n]; i += 3 + n
            else:
                n = data[i + 2]; raw = data[i + 3:i + 3 + n]; i += 3 + n
            row = unpackbits(raw) if compressed else raw
            rows.append(row.ljust(BYTES_PER_ROW, b"\0")); ng += 1
        print("  %6d  raster rows x%d (G=%d, Z=%d)" % (start, ng + nz, ng, nz))
    elif b in (0x0C, 0x1A):
        say("print, %s" % ("FF (more pages)" if b == 0x0C else "SUB (last page)"))
        if prefix and rows:
            im = Image.frombytes("1", (BYTES_PER_ROW * 8, len(rows)), b"".join(rows))
            im.transpose(Image.FLIP_LEFT_RIGHT).point(lambda v: 255 - v).save("%s-%d.png" % (prefix, page))
        page += 1; rows = []; i += 1
    else:
        say("UNKNOWN byte %02x  %s" % (b, data[i:i + 8].hex(" "))); sys.exit(1)
print("pages: %d, total bytes: %d" % (page, len(data)))
