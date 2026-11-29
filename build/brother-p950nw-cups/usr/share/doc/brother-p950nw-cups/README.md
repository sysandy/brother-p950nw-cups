# brother-p950nw-cups

An open-source, 64-bit-clean CUPS driver for the **Brother PT-P950NW** label printer.
It replaces Brother's 32-bit LPR driver and CUPS wrapper. It needs only Debian
packages: `python3`, `python3-pil`, `poppler-utils`, `cups`, `cups-filters`.

It works like the companion `brother-ql1060n` driver: PDFs (e.g. from
`glabels-3-batch`) print 1:1, and continuous labels can be trimmed to their
content (auto length, like P-touch Editor).

## Supported tapes

The `Tape=` value names the tape type and width. The TZe part number on the
cassette works too: `Tape=TZe-231`, `Tape=TZe-FX251`, `Tape=TZe-N201` … The
middle digit of the part number is the width code.

| `Tape=`  | Tape        | Part numbers (examples)      | Printable height | gLabels template |
|----------|-------------|------------------------------|------------------|------------------|
| `TZe3_5` | TZe 3.5 mm  | TZe-N201, TZe-x0x            | 3.4 mm  | TZe 3.5mm Auto … |
| `TZe6`   | TZe 6 mm    | TZe-211, TZe-x1x             | 4.5 mm  | TZe 6mm Auto …   |
| `TZe9`   | TZe 9 mm    | TZe-221, TZe-x2x             | 7.5 mm  | TZe 9mm Auto …   |
| `TZe12`  | TZe 12 mm   | TZe-231, TZe-x3x             | 10.6 mm | TZe 12mm Auto …  |
| `TZe18`  | TZe 18 mm   | TZe-241, TZe-x4x             | 16.5 mm | TZe 18mm Auto …  |
| `TZe24`  | TZe 24 mm   | TZe-251, TZe-x5x             | 22.6 mm | TZe 24mm Auto …  |
| `TZe36`  | TZe 36 mm   | TZe-261, TZe-x6x             | 32.0 mm | TZe 36mm Auto …  |

All TZe variants of a width print the same way: laminated, non-laminated,
flexible ID (FX), strong adhesive (S), and any colour. The printable heights
come from Brother's own PT-P950NW driver tables. The printable band is centred
on the tape.

The "Auto" templates (*Landscape* = text along the tape, *Portrait* = across
it) are in `brother-tze-auto-templates.xml` in the separate
`brother-glabels-templates` project.

**HSe heat-shrink tube** is also defined (`HSe6`, `HSe9`, `HSe12`, `HSe18`,
`HSe24`: 5.8–23.6 mm tube, 4.0–18.1 mm printable). This is still untested:
it uses the TZe command format until it can be checked against a Brother capture.

**Tested on the real printer:** TZe 12 mm, both single and multi-label jobs.
The other widths use the same command format, with Brother's dimensions. The
3.5 mm width code (4) is unconfirmed; if that tape is refused, a capture of a
3.5 mm label from P-touch Editor will settle it.

## How it works

```
PDF ──► brother-p950nw ──► socket://printer:9100
        (pdftoppm 360 dpi, no anti-aliasing → 1-bit → P-touch raster commands)
```

* PDFs go **directly** to the filter (no rescaling by `pdftopdf`). The page
  width must match the tape width (±1.5 mm). Landscape designs (text running
  along the tape) are rotated automatically.
* **Auto length** (`BrLength=Fit`, the default): each label is trimmed to its
  content, plus `BrEndMargin` (default 2 mm) at each end. The printer adds about
  1 mm more. Design on a long canvas, and every page or merge record gets its
  own length.
* `BrLength=Page` prints each page at its designed length.
* The job layout matches what Brother's own driver sends. `make test` re-encodes
  one- and two-label jobs captured from P-touch Editor on macOS (`tests/data/`)
  and requires identical bytes.

## Build and install

```sh
make test          # self-checks
make deb           # -> brother-p950nw-cups_1.1.0_all.deb
sudo apt install ./brother-p950nw-cups_1.1.0_all.deb
```

## Create a queue

The printer listens for raw jobs on TCP 9100:

```sh
PPD=/usr/share/ppd/brother-p950nw/Brother-PT-P950NW.ppd
sudo lpadmin -p P950NW -E -v socket://<printer-ip>:9100 -P $PPD -o Tape=TZe12
```

## Switching tapes

The queue's `Tape` option **must** match the cassette in the printer. The printer
reports the loaded tape on its web page (`http://<printer-ip>/`, under *Media
Type*). The filter refuses a job whose page width doesn't fit the selected tape,
and logs why in `/var/log/cups/error_log`.

1. **Swap the cassette** and close the cover.

2. **Tell the queue** which tape is now loaded:

   ```sh
   sudo lpadmin -p P950NW -o Tape=TZe24        # or the part number: Tape=TZe-251
   ```

3. **Check** the setting (the current value is marked with `*`):

   ```sh
   lpoptions -p P950NW -l | grep Tape
   ```

4. **Use a template of the new width** in gLabels. For example, *Brother
   TZe 24mm Auto Landscape* from the `brother-glabels-templates` project, or
   any template as wide as the tape.

To print a single job on a different tape without changing the queue default:
`lp -d P950NW -o Tape=TZe36 label.pdf`.

**If the printer reports an error:** fix the cause (wrong or empty cassette,
cover open, jam), then clear it on the printer. Remove stuck jobs with
`cancel -a P950NW` and re-enable the queue with `cupsenable P950NW`.

**After upgrading this package**, refresh the queue's copy of the PPD:

```sh
sudo lpadmin -p P950NW -P /usr/share/ppd/brother-p950nw/Brother-PT-P950NW.ppd -o Tape=TZe12
```

## gLabels

* **Auto length**: use the *Brother TZe <width> Auto Landscape* or *Portrait*
  template (a 300 mm canvas), or any long canvas as wide as the tape. Each
  label or merge record is trimmed to its content.
* **Fixed length**: any template as wide as the tape, printed with
  `-o BrLength=Page`.

```sh
glabels-3-batch -o /tmp/labels.pdf labels.glabels   # or -i data.csv for merges
lp -d P950NW /tmp/labels.pdf
```

Each PDF page is one label.

## Options

| Option        | Values                      | Default |
|---------------|-----------------------------|---------|
| `Tape`        | see the tape table          | `TZe12` |
| `BrLength`    | `Fit`, `Page`               | `Fit` (trim to content) |
| `BrEndMargin` | `0mm`, `2mm`, `5mm`, `10mm` | `2mm` (blank at each end when fitting) |
| `BrCut`       | `True`, `False`             | `True` (full cut after each label) |
| `BrHalfCut`   | `True`, `False`             | `True` (half cut, for easy peeling) |
| `BrDither`    | `True`, `False`             | `False` (hard threshold, best for text and barcodes) |

## Debugging

```sh
# Run the filter by hand and decode what it would send:
PPD=$PPD CONTENT_TYPE=application/pdf \
  /usr/lib/cups/filter/brother-p950nw 1 me t 1 "Tape=TZe12" labels.pdf > job.bin
python3 -I tests/decode_raster.py job.bin /tmp/preview   # writes /tmp/preview-N.png
# Send it directly, bypassing CUPS:
nc -q 2 <printer-ip> 9100 < job.bin
```

## Adding tapes

Add an entry to `TAPES` in `brother-p950nw` and a `Tape` choice to the PPD.
