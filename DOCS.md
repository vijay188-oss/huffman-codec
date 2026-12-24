# Huffman codec reference

[CLI commands](#cli-commands) · [Exit codes](#exit-codes) · [Size report](#size-report) · [HUF2 binary header](#huf2-binary-header) · [HUF1 compatibility](#huf1-compatibility) · [Time and space complexity](#time-and-space-complexity) · [Limitations](#limitations)

## CLI commands

I run these commands from `huffman-codec/` in PowerShell with Python 3.11 or newer.
I install the package once so the launcher can find it under `src/`.

```powershell
py -3 -m pip install --user -e .
py -3 -m huffman_codec --help
```

The installed `huffman-codec` command takes the same arguments as
`py -3 -m huffman_codec`.

| Command | What I use it for |
| --- | --- |
| `compress SOURCE OUTPUT` | Write one HUF2 archive to a new file. |
| `decompress SOURCE OUTPUT` | Decode HUF2 or HUF1, check the CRC-32, and write the original bytes to a new file. |
| `compare SOURCE` | Calculate the HUF2 size report without writing an archive. |
| `compare SOURCE SECOND` | Print the report for SOURCE and check both files for byte-for-byte equality. |

For a round trip, I use fresh output names and compare the original with the restored file.

```powershell
py -3 -m huffman_codec compare data/orchard.txt
py -3 -m huffman_codec compress data/orchard.txt orchard.huf
py -3 -m huffman_codec decompress orchard.huf orchard-copy.txt
py -3 -m huffman_codec compare data/orchard.txt orchard-copy.txt
$LASTEXITCODE
```

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Operation succeeded. If I supplied two files, their contents matched. |
| 1 | The two files differed, even if their sizes matched. |
| 2 | Invalid arguments, missing or empty input, existing output, invalid archive, or another file error. |

I check standard error for the reason behind exit code 2. Negative savings alone
do not change the exit code.

## Size report

I use `n` for the original byte count, `k` for the number of distinct byte
values, and `B` for the number of Huffman payload bits before padding.

| Field | Calculation | `data/orchard.txt` |
| --- | --- | ---: |
| Original size | `n` | 423 bytes |
| Distinct bytes | `k` | 27 |
| 8-bit baseline | `8n` | 3,384 bits |
| Fixed-length alphabet baseline | `n × ceil(log2(k))` | 2,115 bits |
| Huffman payload | Sum of frequency × code length for each byte value | 1,784 bits |
| Packed payload | `ceil(B / 8)` | 223 bytes |
| Header overhead | 10-byte prefix plus packed tree | 44 bytes |
| Archive size | Header plus packed payload | 267 bytes |
| Net savings | Original minus archive, divided by original for the percentage | 156 bytes (36.88%) |

The alphabet baseline excludes the cost of storing the alphabet. For `k = 1`,
I report it as `n/a`. The codec uses one zero bit per occurrence in that case.

## HUF2 binary header

I read the first 10 bytes with `struct.Struct(">4sIBB")`. Offsets start at
zero. I use `T = ceil((10k - 1) / 8)` for the packed tree size in bytes.

| Byte offset | Bytes | Field | Encoding |
| ---: | ---: | --- | --- |
| 0 | 4 | Magic | ASCII `HUF2`, hex `48 55 46 32` |
| 4 | 4 | CRC-32 | Unsigned big-endian checksum of the original bytes |
| 8 | 1 | Symbol count minus one | Add 1 to get `k` in the range 1–256 |
| 9 | 1 | Payload padding | Number of unused low bits in the last payload byte, 0–7 |
| 10 | T | Tree | Preorder traversal, padded to a byte boundary |
| 10 + T | To EOF | Payload | Concatenated codes, padded to a byte boundary |

I read both sections most significant bit first. In the tree, `0` starts a
branch followed by its left and right subtrees. A `1` starts a leaf followed
by the eight bits of its byte value. There are `k` leaves and `k - 1` branches,
so the tree uses `9k + (k - 1) = 10k - 1` bits.

In the payload, `0` goes left and `1` goes right. At a leaf I emit its byte
and return to the root. I stop after `8 × payload_bytes - padding` bits.
The tree and payload each have their own zero padding. Only the payload
padding count is stored at offset 9.

For the two bytes `ab` with no newline, I get this 14-byte archive.

```text
48 55 46 32  9e 83 48 6d  01  06  58 6c 40  40
magic        CRC-32       k-1 pad tree      payload
```

The tree takes 19 bits. The payload is `01` followed by six zero bits.

## HUF1 compatibility

I can still decode the older `sample.huf`. HUF1 uses the same checksum layout.
Byte 8 gives the frequency width `w` in bytes (1–8), and byte 9 stores `k - 1`.
At offset 10, each of the `k` entries stores one byte value followed by its
unsigned big-endian count in `w` bytes. The payload starts at `10 + k × (1 + w)`.
I rebuild the tree from the counts and calculate the payload bit count from
the code lengths. New compression always writes HUF2.

## Time and space complexity

I count the file buffers in peak memory. Here `A` is the archive size in
bytes and `m` is the optional second file's size. Code lengths are bounded
by 255 bits for the byte alphabet.

| Operation | Time | Peak memory |
| --- | --- | --- |
| Count frequencies | `O(n)` | `O(n + k)` including the input |
| Build the min-heap and merge nodes | `O(k log k)` | `O(k)` for the heap and tree |
| Compress | `O(n + k log k + B)` | `O(n + k + A)` |
| Decompress HUF2 | `O(k + B + n)` | `O(A + k + n)` |
| Compare | `O(n + k log k + m)` | `O(n + k + m)` |

For a one-file report I set `m = 0`. I compute `B` from the frequency table
without packing the payload. HUF1 decoding adds `O(k log k)` time to rebuild
the tree. Since `k ≤ 256`, the file operations scale linearly with input size.

## Limitations

- I read whole files into memory. The bit buffers only handle packing and unpacking.
- I reject empty input and existing output paths. A one-byte input takes 13 bytes on disk as HUF2.
- I always write a tree, even when the header costs more than the payload saves.
- I preserve file contents only. The archive omits the original path, timestamps, and permissions.
- I use CRC-32 to detect accidental corruption. It cannot authenticate the source of a file.
