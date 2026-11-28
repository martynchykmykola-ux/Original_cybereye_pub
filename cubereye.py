"""CUBEREYE / QUBE: reversible TSV–PNG codec and ordered layer archive."""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image, PngImagePlugin

HEX = "ffffff 000000 808080 ff0000 ff8000 ffff00 00c040 59cfff 1955d1 8629b9".split()
RGB = [tuple(bytes.fromhex(c)) for c in HEX]
DIGIT = {c: str(i) for i, c in enumerate(RGB)}
LAYER = re.compile(r"CUBEREYE_00_X(0|[1-9][0-9]?)_Z(0|[1-9][0-9]?)\.(tsv|png)\Z", re.I)
MAX_CELLS = 1_000_000
MAX_PIXELS = 20_000_000
CELL_KEY = "cubereye_cell"


def parse(text):
    lines = text.splitlines()
    rows = [line.split("\t") for line in lines]
    if not rows or len(rows)*len(rows[0]) > MAX_CELLS:
        raise ValueError("Matrix is empty or too large")
    width = len(rows[0])
    for n, row in enumerate(rows, 1):
        if len(row) != width:
            raise ValueError(f"Row {n}: expected {width} columns, got {len(row)}")
        for x, v in enumerate(row, 1):
            if v not in "0123456789" or len(v) != 1:
                raise ValueError(f"Row {n}, column {x}: expected one digit 0–9, got {v!r}")
    return rows


def serial(rows):
    return "\n".join("\t".join(r) for r in rows) + "\n"


def encode(rows, cell):
    w, h = len(rows[0]), len(rows)
    if cell < 1 or w*h*cell*cell > MAX_PIXELS:
        raise ValueError("Invalid cell size or too many pixels")
    im = Image.new("RGB", (w, h))
    im.putdata([RGB[int(v)] for r in rows for v in r])
    return im.resize((w*cell, h*cell), Image.Resampling.NEAREST)


def decode(im, cell=None):
    if im.format != "PNG" or im.mode != "RGB" or "transparency" in im.info:
        raise ValueError("Expected an opaque RGB PNG from this codec")
    if CELL_KEY in im.info:
        raw = im.info[CELL_KEY]
        if not isinstance(raw, str) or re.fullmatch(r"[1-9][0-9]{0,3}", raw) is None:
            raise ValueError("Invalid CyberEye cell size in PNG metadata")
        stored = int(raw)
        if cell is not None and cell != stored:
            raise ValueError(f"--cell {cell} conflicts with PNG cell size {stored}")
        cell = stored
    elif cell is None:
        raise ValueError("PNG has no CyberEye cell size; supply --cell explicitly for a legacy PNG")
    w, h = im.size
    if cell < 1 or w*h > MAX_PIXELS or w % cell or h % cell or (w//cell)*(h//cell) > MAX_CELLS:
        raise ValueError("Image size does not match cell size or exceeds limits")
    rows = []
    for y in range(0, h, cell):
        row = []
        for x in range(0, w, cell):
            p = im.getpixel((x, y))
            if p not in DIGIT or (
                cell > 1
                and im.crop((x, y, x+cell, y+cell)).getextrema() != tuple((v, v) for v in p)
            ):
                raise ValueError(f"Row {y//cell+1}, column {x//cell+1}: expected a solid palette color")
            row.append(DIGIT[p])
        rows.append(row)
    return rows


def pack(paths, output):
    if not 1 <= len(paths) <= 19:
        raise ValueError("Provide 1–19 TSV layers, including X0_Z0")
    layers = {}
    shape = None
    for path in paths:
        match = LAYER.fullmatch(path.name)
        if not match or match[3].lower() != "tsv" or match[1] != match[2]:
            raise ValueError(f"Expected CUBEREYE_00_Xn_Zn.tsv, got {path.name}")
        n = int(match[1])
        if n in layers:
            raise ValueError(f"Duplicate layer index {n}")
        rows = parse(path.read_text(encoding="utf-8-sig"))
        dims = (len(rows), len(rows[0]))
        if shape is not None and dims != shape:
            raise ValueError(f"Layer {n}: expected dimensions {shape}, got {dims}")
        shape = dims
        layers[n] = rows
    if sorted(layers) != list(range(len(layers))):
        raise ValueError("Layer sequence must start at 0 and advance by N+1 without gaps")
    manifest = {
        "format": "cubereye-stack-v2",
        "rows": shape[0],
        "columns": shape[1],
        "orientation": "TSV row 1 = image top; column A = image left",
        "origin_layer": "X0_Z0",
        "geometry": "undefined; Xn_Zn labels identify order only",
        "composition": "none; all layer values retained independently",
        "palette_rgb_hex": HEX,
        "layers": [],
    }
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as z:
        for n, rows in sorted(layers.items()):
            name = f"CUBEREYE_00_X{n}_Z{n}.tsv"
            z.writestr(name, serial(rows))
            manifest["layers"].append({"index": n, "file": name})
        z.writestr("manifest.json", json.dumps(manifest, indent=2)+"\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("encode", "decode"):
        a = sub.add_parser(cmd)
        a.add_argument("source", type=Path)
        a.add_argument("output", type=Path)
        a.add_argument("--cell", type=int, default=1 if cmd == "encode" else None,
                       help="pixel width/height of one cell (default: 1)" if cmd == "encode"
                       else "verify the stored cell size, or specify it for a legacy PNG")
    a = sub.add_parser("stack")
    a.add_argument("output", type=Path)
    a.add_argument("layers", type=Path, nargs="+")
    a = p.parse_args()
    try:
        expected = {"encode": (".tsv", ".png"), "decode": (".png", ".tsv")}
        if a.cmd == "stack":
            if a.output.suffix.lower() != ".zip":
                raise ValueError("Stack output must end in .zip")
            pack(a.layers, a.output)
        else:
            if (a.source.suffix.lower(), a.output.suffix.lower()) != expected[a.cmd]:
                raise ValueError(f"Expected input/output extensions {expected[a.cmd]}")
            if a.cmd == "encode":
                rows = parse(a.source.read_text(encoding="utf-8-sig"))
                im = encode(rows, a.cell)
                metadata = PngImagePlugin.PngInfo()
                metadata.add_text(CELL_KEY, str(a.cell))
                with a.output.open("xb") as f:
                    im.save(f, format="PNG", pnginfo=metadata)
            else:
                with Image.open(a.source) as im:
                    rows = decode(im, a.cell)
                with a.output.open("x", encoding="utf-8", newline="\n") as f:
                    f.write(serial(rows))
    except (ValueError, OSError, UnicodeError, Image.DecompressionBombError) as e:
        p.exit(2, f"CUBEREYE: {e}\n")
    print(f"OK: {a.output}")


if __name__ == "__main__":
    main()
