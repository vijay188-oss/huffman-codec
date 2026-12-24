import unittest

from huffman_codec.bitio import BitReader, BitWriter


class BitIOTests(unittest.TestCase):
    def test_cross_byte_boundaries(self):
        writer = BitWriter()
        writer.write(5, 3)
        writer.write(0xF0, 8)
        writer.write(3, 2)
        packed = writer.finish()
        self.assertEqual(packed, b"\xbe\x18")

        reader = BitReader(packed, 13)
        self.assertEqual(reader.read(4), 0b1011)
        self.assertEqual(reader.read(9), 0b111000011)
        self.assertEqual(reader.remaining, 0)
        with self.assertRaises(ValueError):
            reader.read()

    def test_all_padding_lengths(self):
        for width in range(1, 9):
            with self.subTest(width=width):
                writer = BitWriter()
                writer.write(1, width)
                self.assertEqual(writer.finish(), bytes([1 << (8 - width)]))

    def test_long_code(self):
        writer = BitWriter()
        value = (1 << 254) | 7
        writer.write(value, 255)
        writer.write(1)
        reader = BitReader(writer.finish())
        self.assertEqual(reader.read(255), value)
        self.assertEqual(reader.read(), 1)
        self.assertEqual(reader.remaining, 0)

    def test_invalid_values_and_lengths(self):
        for value, width in ((0, 0), (-1, 1), (4, 2)):
            with self.assertRaises(ValueError):
                BitWriter().write(value, width)
        for data, length in ((b"", 1), (b"\x00", 0), (b"\x01", 7)):
            with self.assertRaises(ValueError):
                BitReader(data, length)
        with self.assertRaises(ValueError):
            BitReader(b"").read()
