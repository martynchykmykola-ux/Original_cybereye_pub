import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, PngImagePlugin
from cubereye import CELL_KEY, RGB
from overlap import BACKGROUND, render

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples" / "synthetic.tsv"

class CyberEye(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT/"cubereye.py"), *map(str, args)],
                              capture_output=True)

    def test_cli_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            png, tsv = Path(tmp)/"a.png", Path(tmp)/"b.tsv"
            self.cli("encode", SOURCE, png, "--cell", 16).check_returncode()
            self.cli("decode", png, tsv).check_returncode()
            self.assertEqual(tsv.read_bytes(), SOURCE.read_bytes())
            with Image.open(png) as img:
                self.assertEqual(img.info[CELL_KEY], "16")
                self.assertEqual(img.getpixel((0, 0)), RGB[2])

    def test_conflicting_size_rejected_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            png, tsv = Path(tmp)/"a.png", Path(tmp)/"b.tsv"
            self.cli("encode", SOURCE, png, "--cell", 16).check_returncode()
            for wrong in (8, 1, 32):
                with self.subTest(wrong=wrong):
                    result = self.cli("decode", png, tsv, "--cell", wrong)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(b"conflicts with PNG cell size 16", result.stderr)
                    self.assertFalse(tsv.exists())
            self.cli("decode", png, tsv, "--cell", 16).check_returncode()

    def test_legacy_png_requires_explicit_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            png, tsv = ROOT/"examples"/"eye.png", Path(tmp)/"b.tsv"
            self.assertIn(b"supply --cell explicitly", self.cli("decode", png, tsv).stderr)
            self.assertFalse(tsv.exists())
            self.cli("decode", png, tsv, "--cell", 16).check_returncode()
            self.assertEqual(tsv.read_bytes(), SOURCE.read_bytes())

    def test_invalid_metadata_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            png, tsv = Path(tmp)/"a.png", Path(tmp)/"b.tsv"
            for value in ("0", "01", "-2", "99999", "sixteen"):
                with self.subTest(value=value):
                    metadata = PngImagePlugin.PngInfo()
                    metadata.add_text(CELL_KEY, value)
                    Image.new("RGB", (16, 16), RGB[0]).save(png, pnginfo=metadata)
                    result = self.cli("decode", png, tsv, "--cell", 16)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(b"Invalid CyberEye cell size", result.stderr)
                    self.assertFalse(tsv.exists())

    def test_default_cell_and_canonical_tsv(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, png, out = (Path(tmp)/name for name in ("a.tsv", "a.png", "out.tsv"))
            a.write_bytes(bytes.fromhex("efbbbf") + b"0\t1\r\n9\t8\r\n")
            self.cli("encode", a, png).check_returncode()
            self.cli("decode", png, out).check_returncode()
            self.assertEqual(out.read_bytes(), b"0\t1\n9\t8\n")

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
                manifest = json.loads(z.read("manifest.json"))
                self.assertEqual(manifest["format"], "cubereye-stack-v2")
                self.assertEqual(manifest["origin_layer"], "X0_Z0")
                self.assertNotIn("attention_center_layer", manifest)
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
