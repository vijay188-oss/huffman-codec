# huffman-codec

Compress and restore nonempty files with Python 3.11 or newer. All runtime
dependencies are in the standard library. Files are read into memory as bytes,
so line endings, text encodings and binary data are preserved.

From the project directory, install the command and try a round trip.

```sh
python -m pip install .
huffman-codec compress data/orchard.txt orchard.huf
huffman-codec decompress orchard.huf restored.txt
huffman-codec compare data/orchard.txt restored.txt
```

Use a new output path for each operation. Existing files are left untouched.
The comparison prints both sizes, the second size as a percentage of the
first, and whether the contents match. Identical files return status 0.
Different files return 1. Errors such as missing or empty inputs return 2.

To run directly from a source checkout in PowerShell, use the Python launcher.

```powershell
$env:PYTHONPATH = "src"
py -3 -m huffman_codec --help
py -3 -m unittest discover -s tests -v
```

The Python API exposes `huffman_codec.compress(data)` and
`huffman_codec.decompress(archive)`. Both accept and return bytes and raise
`ValueError` for empty input. Decompression also rejects damaged archives.

The custom HUF1 format stores a CRC-32 checksum and byte frequencies ahead of
the packed bits. The frequency table can make short or already compressed
files larger. Only use `decompress` with archives produced by this codec.
