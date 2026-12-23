import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from huffman_codec.cli import main


class CliTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.source = root / "input file.bin"
        self.archive = root / "packed.huf"
        self.output = root / "restored.bin"
        self.source.write_bytes(bytes(range(256)))

    def invoke(self, command, first, second=None, expected=0):
        args = [command, str(first)]
        if second is not None:
            args.append(str(second))
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = main(args)
        self.assertEqual(status, expected, stderr.getvalue())
        if expected == 2:
            return stderr.getvalue()
        self.assertEqual(stderr.getvalue(), "")
        return stdout.getvalue()

    def test_round_trip(self):
        self.invoke("compress", self.source, self.archive)
        self.invoke("decompress", self.archive, self.output)
        self.assertEqual(self.output.read_bytes(), self.source.read_bytes())
        report = self.invoke("compare", self.source, self.output)
        self.assertIn("identical", report)
        self.assertIn("256 bytes", report)

    def test_same_size_different_contents(self):
        self.output.write_bytes(bytes(256))
        report = self.invoke("compare", self.source, self.output, 1)
        self.assertIn("differ", report)

    def test_comparison_report(self):
        self.source.write_bytes(b"abbc")
        report = self.invoke("compare", self.source)
        self.assertIn("Original size: 4 bytes", report)
        self.assertIn("Fixed-length (8 bits/byte): 32 bits", report)
        self.assertIn("ceil(log2(k)) = 2): 8 bits", report)
        self.assertIn("Huffman payload: 6 bits (1 byte packed)", report)
        self.assertIn("Header overhead: 14 bytes", report)
        self.assertIn("Archive size: 15 bytes", report)
        self.assertIn("Net savings: -11 bytes (-275.00%)", report)

    def test_single_byte_file(self):
        self.source.write_bytes(b"\xff")
        self.invoke("compress", self.source, self.archive)
        self.invoke("decompress", self.archive, self.output)
        self.assertEqual(self.output.read_bytes(), b"\xff")
        report = self.invoke("compare", self.source)
        self.assertIn("n/a (one symbol)", report)
        self.assertIn("Huffman payload: 1 bit (1 byte packed)", report)

    def test_positive_net_savings(self):
        self.source.write_bytes(b"ab" * 100)
        report = self.invoke("compare", self.source)
        self.invoke("compress", self.source, self.archive)
        self.assertEqual(self.archive.stat().st_size, 38)
        self.assertIn("Net savings: 162 bytes (81.00%)", report)

    def test_missing_and_empty_files(self):
        for message in ("file not found", "empty file"):
            for command in ("compress", "decompress", "compare"):
                with self.subTest(command=command, message=message):
                    error = self.invoke(command, self.archive, self.output, 2)
                    self.assertIn(message, error)
                    self.assertIn(str(self.archive), error)
                    self.assertFalse(self.output.exists())
            self.archive.touch()

    def test_existing_output_is_preserved(self):
        self.output.write_bytes(b"keep me")
        error = self.invoke("compress", self.source, self.output, 2)
        self.assertIn("already exists", error)
        self.assertEqual(self.output.read_bytes(), b"keep me")

    def test_invalid_archive_leaves_no_output(self):
        self.invoke("decompress", self.source, self.output, 2)
        self.assertFalse(self.output.exists())
