import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
from cubereye import RGB
from overlap import BACKGROUND, render

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples" / "synthetic.tsv"

class CyberEye(unittest.TestCase):
    def test_cli_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            png, tsv = Path(tmp)/"a.png", Path(tmp)/"b.tsv"
            for action, source, target in [("encode", SOURCE, png), ("decode", png, tsv)]:
                subprocess.run([sys.executable, str(ROOT/"cubereye.py"), action, str(source), str(target),
                                "--cell", "4"], check=True, capture_output=True)
            self.assertEqual(tsv.read_bytes(), SOURCE.read_bytes())
            with Image.open(png) as img:
                self.assertEqual(img.getpixel((0,0)), RGB[2])

    def test_19_layers_retain_distinct_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            layers = [p/f"CUBEREYE_00_X{i}_Z{i}.tsv" for i in range(19)]
            for i, layer in enumerate(layers):
                layer.write_bytes(f"{i%10}\t{i//10}\n".encode())
            out = p / "stack.zip"
            subprocess.run([sys.executable, str(ROOT/"cubereye.py"), "stack", str(out),
                            *map(str, reversed(layers))], check=True, capture_output=True)
            with ZipFile(out) as z:
                for layer in layers:
                    self.assertEqual(z.read(layer.name), layer.read_bytes())

    def test_crossed_shifts_and_white_zero(self):
        im = render([["0"]], 2)
        self.assertEqual(im.size, (60,60))
        self.assertEqual(im.getpixel((0,0)), RGB[0])
        self.assertEqual(im.getpixel((33,30)), RGB[0])
        self.assertEqual(im.getpixel((30,15)), RGB[0])
        self.assertEqual(im.getpixel((3,45)), RGB[0])
        self.assertEqual(im.getpixel((0,15)), BACKGROUND)
