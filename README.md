# huffman-codec

Compress and restore nonempty files with Python 3.11 or newer. All runtime
dependencies are in the standard library. Files are read into memory as bytes,
so line endings, text encodings and binary data are preserved.

From the project directory, install the command and try a round trip.

```sh
python -m pip install .
huffman-codec compare data/orchard.txt
huffman-codec compress data/orchard.txt orchard.huf
huffman-codec decompress orchard.huf orchard-restored.txt
huffman-codec compare data/orchard.txt orchard-restored.txt
```

Use a new output path for each operation. Existing files are left untouched.
With a second file, `compare` also checks for byte-for-byte equality.
Identical files return status 0. Different files return 1. Errors such as
missing or empty inputs return 2.

In PowerShell, start in the project directory. Install once with the same
Python launcher you use to run the commands.

```powershell
py -3 -m pip install --user -e .
py -3 -m huffman_codec compare data/orchard.txt
py -3 -m unittest discover -s tests -v
```

## Size report

`compare SOURCE` measures what `compress` would write without creating a file.
For an input of `n` bytes with `k` distinct byte values, it reports two
fixed-length baselines. The first uses `8 * n` bits. The second uses
`ceil(log2(k)) * n` bits, excluding the cost of storing the alphabet.
For a single symbol, the second baseline is marked as inapplicable.

The payload bit count excludes padding. The packed size rounds up to a whole
byte. Header overhead includes the tree and its padding. Net savings equal
the original size minus the complete archive size. A negative value means
the archive is larger than the input.

## Python API

The Python API exposes `huffman_codec.compress(data)` and
`huffman_codec.decompress(archive)`. Both accept and return bytes and raise
`ValueError` for empty input. Decompression also rejects damaged archives.
`compression_stats(data)` returns the sizes used by the report.

`count_frequencies(data)` counts each byte. `build_tree(counts)` requires
a nonempty table of positive counts. The min-heap resolves equal frequencies
by byte value first, then by branch creation order. A single byte value
gets the one-bit code `0`.

## Archive layout

HUF2 starts with a 10-byte prefix containing the four bytes `HUF2`, the
original data's CRC-32 (four bytes, big-endian), `k - 1` (one byte), and
the number of payload padding bits (one byte).

The tree follows in preorder. A zero bit marks a branch, followed by its
left and right subtrees. A one bit marks a leaf, followed by its eight-bit
byte value. The tree takes `10 * k - 1` bits. The payload follows on the
next byte boundary. Both sections use the most significant bit first and
zero padding on the right. The decoder also reads older HUF1 archives.
