# Huffman codec lab log

## 1. Getting the same tree twice

I started with HUF1, which stored byte counts. On decompression I had to
rebuild the same tree from a table sorted by byte value. Counting the input
gave me a different insertion order whenever a larger byte came first.

I tested `00 01 02 03 04 04` and its reverse. The first two merges produced
two branches of weight 2, which tied with byte `04`. I ranked leaves by
byte value and numbered branches from 256 in merge order. Both inputs gave
`04` the code `10`, `00` the code `110`, and `01` the code `111`.

## 2. Checking the cost of the frequency table

I compressed `data/orchard.txt` from 423 bytes to 287 bytes with HUF1.
The payload used 223 bytes. The other 64 bytes came from the 10-byte prefix
and 27 pairs of byte values and one-byte counts.

The count width applied to every entry. If just one count reached 256,
all 27 entries would need a second count byte. I wanted the header size to
depend only on how many distinct bytes I had.

## 3. Packing the tree

I switched to preorder traversal for HUF2. I wrote one bit per node and
eight extra bits per leaf. For the orchard sample I got 27 leaves and 26
branches, or `27 × 9 + 26 = 269` bits. That took 34 bytes after padding.
The new archive used `10 + 34 + 223 = 267` bytes. All 20 bytes I saved over
HUF1 came from the header.

I kept the tree and payload on separate byte boundaries. On this file I
spent three zero bits at the end of the tree, but I could start a fresh
reader at byte 44. I also had to check the tree itself. I added tests for
duplicate leaves, a branch deeper than the leaf count permits, and nonzero
tree padding.

## 4. Reproducing bit-padding bugs

I used `ab` because I could check the last byte by hand. Its codes were
`0` and `1`, so the writer stored `01000000` (`0x40`). I changed the padding
count from 6 to 0 in a copy of the archive. The decoder read six extra
`a` bytes and the CRC check rejected the result. I couldn't strip trailing
zeroes either, since `0` was a valid code.

I tried the opposite error with `cbba`. Its six bits were `11 0 0 10`.
I changed the padding count from 2 to 3. That cut off the last bit of
`10`, and the reader reported `unexpected end of bit stream`.

I used `(-B) % 8` for the padding count. With `abababab`, the eight codes
filled one byte (`0x55`) and the formula gave 0. I checked all eight padding
lengths in `tests/test_bitio.py`. I also tried nine copies of `x`. The two
payload bytes were both zero, and the seven padding bits left exactly nine
occurrences to restore.

## 5. Measuring short files

I ran `compare` on both sample files and checked the archive sizes on disk.

| File | Original | Packed payload | Header | Archive | Net savings |
| --- | ---: | ---: | ---: | ---: | ---: |
| `orchard.txt` | 423 B | 223 B | 44 B | 267 B | 156 B |
| `greetings.txt` | 122 B | 77 B | 67 B | 144 B | −22 B |

The greetings file had 45 distinct byte values. I saved 45 bytes in the
payload and spent 67 on the header. Reporting only the payload would have
shown a saving on a file that grew by 18.03%.

I checked the arithmetic with `abbc`. Four input bytes took six code bits,
which rounded up to one byte. The 14-byte header brought the total to 15.
I added a CLI test for the reported loss of 11 bytes.

## 6. Round-trip checks

I ran `py -3 -B -m unittest discover -s tests` and got 27 passing tests.
I checked each possible one-byte input from `00` through `ff`. I also
decoded the old 287-byte `sample.huf` and compared the result with
`data/orchard.txt`. All 423 bytes matched.
