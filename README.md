# CyberEye / Цифрооко

**Коля Мартинчук і Толік** · Project by Mykola Martynchuk, with Tolik as AI collaborator.

A local Python tool for turning a rectangular grid of digits into a color PNG and reading the exact digits back. Also previews two crossed sequences of shifted layers without blending their palette colors. No GPU, model, cloud account, or network access is needed at runtime. The CyberEye command-line entry point is named `cubereye.py`.

## First demo: digits in, same digits out

[Input TSV](examples/synthetic.tsv) → [palette PNG](examples/eye.png) → recovered TSV.

![The same 25 × 25 cells: digits on the left, full palette encoding on the right](examples/digits-to-color.png)

The fade in the left panel is just an illustration. The exact, reversible image is the separate palette PNG linked above.

```text
Input     (row 13, first 12 cells): 2 8 7 6 5 4 3 9 1 0 0 0
Recovered (row 13, first 12 cells): 2 8 7 6 5 4 3 9 1 0 0 0
Full file: all 625 digits match; this canonical TSV fixture round-trips byte for byte.
```

## Quick start (Windows CMD)

From the repository folder:

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe cubereye.py encode examples\synthetic.tsv eye.png --cell 16
.venv\Scripts\python.exe cubereye.py decode eye.png recovered.tsv
fc /b examples\synthetic.tsv recovered.tsv
.venv\Scripts\python.exe overlap.py examples\synthetic.tsv cross.png --layers 19
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

On macOS or Linux, use `.venv/bin/python` and forward slashes.

## Format and shifts

- Input is a rectangular UTF-8 TSV with one digit from 0 to 9 per cell and no headings. Export a copy from Calc or Excel as tab-separated text. Blank cells are not zeros. Decoding writes canonical UTF-8 TSV: no BOM, LF line endings, and one final newline. Exported TSV with CRLF or a BOM preserves digit values and positions, not necessarily the original file bytes.
- Row 1 stays at the top and column A stays at the left. New CyberEye PNGs store the cell size; the decoder detects it and rejects a conflicting `--cell`. For a legacy PNG without metadata, pass the original size explicitly (e.g. `--cell 16` for the bundled `examples/eye.png`); the decoder cannot infer it reliably. The PNG codec is lossless for its own opaque RGB images. A photo, JPEG, or resized image is not a codec input.
- Palette: 0 white, 1 black, 2 gray, 3 red, 4 orange, 5 yellow, 6 green, 7 light blue, 8 blue, 9 violet.
- From layer 0 through layer 18, the first sequence shifts one cell right and down per step; the second shifts left and down. Each cell in the crossed preview stores the first direction in its top two micro-rows and the second direction in its bottom two. Layer slots run in order. White 0 is a value; a dark blue-gray slot is empty. This is a shift visualization, not an attention measurement or a model-weight editor.
- For several independent matrices rather than repeated views of one grid, `cubereye.py stack stack.zip CUBEREYE_00_X0_Z0.tsv CUBEREYE_00_X1_Z1.tsv` saves them independently with a manifest. You can pass 1–19 contiguous layers of equal shape. New archives use manifest format `cubereye-stack-v2` with `origin_layer`; v1 archives keep their original field and do not need to be rewritten.
- Outputs already on disk are never replaced.

## Second demo: crossed diagonal layers

![Two crossed diagonal sequences from the synthetic TSV](examples/cross.png)

The bundled example is synthetic. Bug reports and ideas are welcome in Issues. Please use synthetic examples when possible; do not post private tables, photos, or credentials.

MIT license. See [LICENSE](LICENSE).
