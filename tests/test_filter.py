#!/usr/bin/python3
"""
Tests for the brother-p950nw filter.

  python3 -I tests/test_filter.py

Includes a byte-for-byte comparison against a job captured from Brother's
own macOS PT-P950NW driver (tests/data/).
"""
import importlib.machinery
import importlib.util
import os
import random
import struct
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
FILTER = os.path.join(HERE, "..", "brother-p950nw")

sys.dont_write_bytecode = True     # don't leave __pycache__ behind
loader = importlib.machinery.SourceFileLoader("brp", FILTER)
spec = importlib.util.spec_from_loader("brp", loader)
brp = importlib.util.module_from_spec(spec)
loader.exec_module(brp)

failures = 0


def check(name, cond, detail=""):
    global failures
    print("%-62s %s" % (name, "ok" if cond else "FAIL " + detail))
    if not cond:
        failures += 1


def unpackbits(b):
    out, j = bytearray(), 0
    while j < len(b):
        n = b[j]; j += 1
        if n < 128:
            out += b[j:j + n + 1]; j += n + 1
        elif n > 128:
            out += bytes([b[j]]) * (257 - n); j += 1
    return bytes(out)


def raster_rows(job, start):
    """Decode G/Z rows from `start`; returns (rows, index after them)."""
    i, rows = start, []
    while job[i] in (0x47, 0x5A):
        if job[i] == 0x5A:
            rows.append(bytes(brp.BYTES_PER_ROW)); i += 1
        else:
            (n,) = struct.unpack("<H", job[i + 1:i + 3])
            rows.append(unpackbits(job[i + 3:i + 3 + n])); i += 3 + n
    return rows, i


tze12 = brp.TAPES["TZe12"]

# --- 1. byte-for-byte comparison with Brother's own driver ------------------
cap = open(os.path.join(HERE, "data", "brother-mac-tze12.bin"), "rb").read()
rows, _ = raster_rows(cap, cap.index(b"\x4D\x02") + 2)
bm = Image.frombytes("1", (brp.HEAD_DOTS, len(rows)), b"".join(rows))
ours = brp.encode_bitmaps(tze12, [(bm, len(rows))])
if ours == cap:
    check("identical to Brother driver output (TZe 12mm, %d rows)" % len(rows), True)
else:
    k = next((k for k, (a, b) in enumerate(zip(ours, cap)) if a != b), min(len(ours), len(cap)))
    check("identical to Brother driver output", False,
          "differs at byte %d: ours %s / brother %s" % (k, ours[k:k + 8].hex(), cap[k:k + 8].hex()))

cap2 = open(os.path.join(HERE, "data", "brother-mac-tze12-2copies.bin"), "rb").read()
r1, i = raster_rows(cap2, cap2.index(b"\x4D\x02") + 2)
r2, _ = raster_rows(cap2, cap2.index(b"\x4D\x02", i) + 2)
bms = [(Image.frombytes("1", (brp.HEAD_DOTS, len(r)), b"".join(r)), len(r)) for r in (r1, r2)]
ours = brp.encode_bitmaps(tze12, bms)
if ours == cap2:
    check("identical to Brother driver output (2 labels in one job)", True)
else:
    k = next((k for k, (a, b) in enumerate(zip(ours, cap2)) if a != b), min(len(ours), len(cap2)))
    check("identical to Brother driver output (2 labels)", False,
          "differs at byte %d: ours %s / brother %s" % (k, ours[k:k + 8].hex(), cap2[k:k + 8].hex()))

# --- 2. every tape: printable band centred on the head ----------------------
for key, tape in brp.TAPES.items():
    tw, pw = brp.tape_dots(tape), tape["printable"]
    page = Image.new("L", (tw, 400), 255)
    hm = (tw - pw) // 2
    page.putpixel((hm, 100), 0)               # first printable dot
    page.putpixel((hm + pw - 1, 100), 0)      # last printable dot
    page.putpixel((hm - 1, 120), 0)           # just outside: must be dropped
    bm, n = brp.page_to_bitmap(page, tape)
    left = (brp.HEAD_DOTS - pw) // 2
    unm = bm.transpose(Image.FLIP_LEFT_RIGHT)
    cols = [x for x in range(brp.HEAD_DOTS) if unm.getpixel((x, 100 - brp.FEED_DOTS))]
    total = sum(1 for v in bm.getdata() if v)
    good = cols == [left, left + pw - 1] and total == 2 and n == 400 - 2 * brp.FEED_DOTS
    cmd = brp.page_commands(tape, n, 0, True, bm)
    good &= cmd[3:7] == bytes([0xCE, tape["kind"], tape["width_code"], 0])
    check("%-6s %-5s printable %3d dots at pins %3d..%3d" % (key, "%gmm" % tape["width_mm"], pw, left, left + pw - 1),
          good, "cols %s total %d rows %d" % (cols, total, n))

# wrong tape width is refused
try:
    brp.page_to_bitmap(Image.new("L", (brp.tape_dots(brp.TAPES["TZe24"]), 1000), 255), tze12)
    check("24mm page refused on TZe 12mm", False)
except brp.FilterError:
    check("24mm page refused on TZe 12mm", True)

# landscape design (text along the tape) is rotated clockwise
land = Image.new("L", (1000, brp.tape_dots(tze12)), 255)
ImageDraw.Draw(land).rectangle([100, 70, 140, 100], fill=0)        # mark near the start
bm, n = brp.page_to_bitmap(land, tze12)
first_ink_row = next(r for r in range(n) if any(bm.getpixel((x, r)) for x in range(brp.HEAD_DOTS)))
check("landscape page rotated; start of design printed first", n == 1000 - 28 and first_ink_row < 150,
      "rows %d first ink %d" % (n, first_ink_row))

# --- 3. auto length -----------------------------------------------------------
long_page = Image.new("L", (brp.tape_dots(tze12), 3000), 255)
ImageDraw.Draw(long_page).rectangle([40, 500, 120, 899], fill=0)  # 400 rows of ink
_, n = brp.page_to_bitmap(long_page, tze12, fit=True)
check("fit: trimmed to 400 ink rows", n == 400, str(n))
_, n = brp.page_to_bitmap(long_page, tze12, fit=True, extra_margin=28)
check("fit: extra margin added at both ends", n == 456, str(n))
_, n = brp.page_to_bitmap(long_page, tze12, fit=False)
check("fit off: page length kept", n == 3000 - 28, str(n))
_, n = brp.page_to_bitmap(Image.new("L", (brp.tape_dots(tze12), 3000), 255), tze12, fit=True)
check("fit: blank page left at page length", n == 3000 - 28, str(n))

# --- 4. job structure -------------------------------------------------------
bl = brp.page_to_bitmap(Image.new("L", (brp.tape_dots(tze12), 300), 255), tze12)
job = brp.encode_bitmaps(tze12, [bl, bl, bl])
hdr = len(brp.job_header())
p0 = len(brp.page_commands(tze12, bl[1], 0, False, bl[0]))
pn = len(brp.page_commands(tze12, bl[1], 1, False, bl[0]))
ends = [job[hdr + p0 + pn * k - 1] for k in (0, 1, 2)]
check("multi-label: FF, FF, then SUB after the last label", ends == [0x0C, 0x0C, 0x1A], str(ends))
z = job.index(b"\x1B\x69\x7A")
check("blank rows sent as Z", job[z + 13 + 25] == 0x5A)
nocut = brp.page_commands(tze12, bl[1], 0, True, bl[0], cut=False, half_cut=False)
check("no cut / no half cut flags", b"\x1B\x69\x4D\x00" in nocut and b"\x1B\x69\x4B\x08" in nocut)

random.seed(1)
ok = True
for _ in range(500):
    row = bytes(random.choice([0, 0, 0, 255, random.randrange(256)]) for _ in range(70))
    ok &= unpackbits(brp.packbits(row)) == row
check("packbits round-trips 500 random rows", ok)

# --- 5. tape names ------------------------------------------------------------
for part, mm in (("TZe-N201", 3.5), ("TZe-211", 6), ("TZe-221", 9), ("TZe-231", 12),
                 ("TZe-241", 18), ("TZe-251", 24), ("TZe-261", 36), ("TZe-FX251", 24)):
    check("part number %-9s -> %gmm" % (part, mm), brp.resolve_tape(part)["width_mm"] == mm)
for bad in ("TZe-271", "TZe-2", "DK2205"):
    try:
        brp.resolve_tape(bad)
        check("unknown tape %s refused" % bad, False)
    except brp.FilterError:
        check("unknown tape %s refused" % bad, True)

# tape names through the whole filter --------------------------------
with tempfile.TemporaryDirectory() as tmp:
    pdf = os.path.join(tmp, "l.pdf")
    Image.new("L", (brp.tape_dots(tze12), 600), 255).save(pdf, resolution=360)
    for name in ("TZe12", "tze12", "TZe-12", "TZe-231", "TZe-FX231", "TZe-S231"):
        r = subprocess.run([sys.executable, "-I", FILTER, "1", "u", "t", "1", "Tape=" + name, pdf],
                           capture_output=True, env=dict(os.environ, CONTENT_TYPE="application/pdf", PPD=""))
        i = r.stdout.find(b"\x1B\x69\x7A")
        check("Tape=%s accepted as 12mm" % name, r.returncode == 0 and i > 0 and r.stdout[i + 5] == 12,
              r.stderr.decode()[-120:])
    r = subprocess.run([sys.executable, "-I", FILTER, "1", "u", "t", "1", "Tape=TZe36", pdf],
                       capture_output=True, env=dict(os.environ, CONTENT_TYPE="application/pdf", PPD=""))
    check("12mm page on Tape=TZe36 refused with a message",
          r.returncode == 1 and b"loaded tape is TZe 36mm" in r.stderr, r.stderr.decode()[-120:])

print("\n%s" % ("ALL PASSED" if failures == 0 else "%d FAILURE(S)" % failures))
sys.exit(1 if failures else 0)
