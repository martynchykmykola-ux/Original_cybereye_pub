"""Render two offset stacks of one TSV without blending palette values."""
import argparse
from pathlib import Path
from PIL import Image
from cubereye import RGB, parse

BACKGROUND = (22, 30, 45)

def canvas(rows, layers):
    if not 1 <= layers <= 19:
        raise ValueError("Layers must be between 1 and 19")
    h, w = len(rows), len(rows[0])
    W, H = w + layers - 1, h + layers - 1
    if W * H * 900 > 20_000_000:
        raise ValueError("Output is too large")
    return W, H

def render(rows, layers):
    W, H = canvas(rows, layers)
    im = Image.new("RGB", (W * 30, H * 30), BACKGROUND)
    # Separate two directions within each output cell; no compositing.
    for direction in range(2):
        for k in range(layers):
            dx = layers - 1 - k if direction else k
            off_x, off_y = (k % 10) * 3, (k // 10) * 6 + direction * 15
            for y, row in enumerate(rows):
                for x, digit in enumerate(row):
                    X, Y = (x + dx) * 30 + off_x, (y + k) * 30 + off_y
                    im.paste(RGB[int(digit)], (X, Y, X + 3, Y + 6))
    return im

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--layers", type=int, default=19)
    a = p.parse_args()
    try:
        if a.input.suffix.lower() != ".tsv" or a.output.suffix.lower() != ".png":
            raise ValueError("Expected .tsv input and .png output")
        img = render(parse(a.input.read_text(encoding="utf-8-sig")), a.layers)
        with a.output.open("xb") as out:
            img.save(out, format="PNG")
    except (ValueError, OSError) as e:
        p.exit(2, f"CyberEye: {e}\n")

if __name__ == "__main__":
    main()
