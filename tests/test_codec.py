import unittest
from pathlib import Path
from random import Random

from huffman_codec import compress, decompress

DATA = Path(__file__).resolve().parents[1] / "data"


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
                self.assertEqual(decompress(compress(data)), data)

    def test_repetitive_text_shrinks(self):
        data = (DATA / "orchard.txt").read_bytes()
        archive = compress(data)
        self.assertLess(len(archive), len(data))
        self.assertEqual(decompress(archive), data)

    def test_empty_input(self):
        for operation in (compress, decompress):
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
