import unittest
from pathlib import Path
from random import Random

from huffman_codec import (
    build_tree,
    compress,
    compression_stats,
    count_frequencies,
    decompress,
)
from huffman_codec.codec import _codes

DATA = Path(__file__).resolve().parents[1] / "data"


class TreeTests(unittest.TestCase):
    def test_byte_counts(self):
        self.assertEqual(count_frequencies(b"\xff\x00\xff"), {0: 1, 255: 2})
        self.assertEqual(count_frequencies(b""), {})

    def test_invalid_tables(self):
        for table in ({}, {0: 0}, {1: -1}, {256: 1}):
            with self.subTest(table=table), self.assertRaises(ValueError):
                build_tree(table)

    def test_tied_leaves_and_branches(self):
        data = bytes([0, 1, 2, 3, 4, 4])
        expected = {0: (6, 3), 1: (7, 3), 2: (0, 2), 3: (1, 2), 4: (2, 2)}
        for order in (data, data[::-1]):
            tree = build_tree(count_frequencies(order))
            self.assertEqual(_codes(tree), expected)
        self.assertEqual(compress(data), compress(data))

    def test_single_symbol(self):
        data = b"\x00" * 9
        self.assertEqual(_codes(build_tree(count_frequencies(data))), {0: (0, 1)})
        archive = compress(data)
        self.assertEqual(archive[-2:], b"\x00\x00")
        self.assertEqual(decompress(archive), data)


class CodecTests(unittest.TestCase):
    def test_round_trip(self):
        for data in (
            b"\x00",
            b"\xff" * 65536,
            b"ab" * 4,
            b"a\r\nb\rc\n\x00\xff",
            bytes(range(256)),
            Random(42).randbytes(8192),
            (DATA / "greetings.txt").read_bytes(),
        ):
            with self.subTest(size=len(data)):
                archive = compress(data)
                self.assertEqual(decompress(archive), data)
                self.assertEqual(compression_stats(data).archive_bytes, len(archive))

    def test_single_byte_values(self):
        for symbol in range(256):
            data = bytes([symbol])
            with self.subTest(symbol=symbol):
                self.assertEqual(decompress(compress(data)), data)

    def test_archive_layout(self):
        archive = bytes.fromhex("48554632 9e83486d 01 06 586c40 40")
        self.assertEqual(compress(b"ab"), archive)
        self.assertEqual(decompress(archive), b"ab")

    def test_legacy_archives(self):
        self.assertEqual(decompress(bytes.fromhex("485546316afd69f301026101620263018c")), b"abbc")
        self.assertEqual(decompress(bytes.fromhex("485546311c9bea0a0100780300")), b"xxx")

    def test_malformed_tree(self):
        archive = compress(b"ab")
        for tree in (b"\x00\x00\x00", b"\x58\x6c\x20", b"\x58\x6c\x41"):
            with self.subTest(tree=tree), self.assertRaises(ValueError):
                decompress(archive[:10] + tree + archive[13:])

    def test_invalid_padding_count(self):
        archive = compress(b"abc")
        with self.assertRaisesRegex(ValueError, "padding"):
            decompress(archive[:9] + b"\x08" + archive[10:])

    def test_partial_final_code(self):
        archive = compress(b"cbba")
        with self.assertRaisesRegex(ValueError, "end of bit stream"):
            decompress(archive[:9] + b"\x03" + archive[10:])

    def test_repetitive_text_shrinks(self):
        data = (DATA / "orchard.txt").read_bytes()
        archive = compress(data)
        self.assertLess(len(archive), len(data))
        self.assertEqual(decompress(archive), data)

    def test_empty_input(self):
        for operation in (compress, decompress, compression_stats):
            with self.assertRaisesRegex(ValueError, "empty"):
                operation(b"")

    def test_truncated_archive(self):
        archive = compress(b"mississippi")
        for end in range(len(archive)):
            with self.subTest(end=end), self.assertRaises(ValueError):
                decompress(archive[:end])

    def test_corruption(self):
        archive = compress(b"abababab")
        for bad in (
            b"wrong" + archive[5:],
            archive + b"\x00",
            archive[:-1] + bytes([archive[-1] ^ 0xC0]),
            compress(b"x")[:-1] + b"\x01",
            compress(b"x")[:-1] + b"\x80",
        ):
            with self.subTest(archive=bad), self.assertRaises(ValueError):
                decompress(bad)
