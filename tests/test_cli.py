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

    def invoke(self, command, first, second, expected=0):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = main([command, str(first), str(second)])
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
