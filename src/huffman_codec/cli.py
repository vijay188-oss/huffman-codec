import argparse
import sys
from pathlib import Path

from .codec import compress, decompress


def _read(path: Path) -> bytes:
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise ValueError(f"file not found: {path}") from None
    if not data:
        raise ValueError(f"empty file: {path}")
    return data


def _compare(first: Path, second: Path) -> int:
    a, b = _read(first), _read(second)
    print(f"{first}: {len(a)} bytes")
    print(f"{second}: {len(b)} bytes ({len(b) / len(a):.2%} of first)")
    if a == b:
        print("Files are identical.")
        return 0
    print("Files differ.")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="huffman-codec")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, description in [
        ("compress", "encode a file as a Huffman archive"),
        ("decompress", "restore a file from a Huffman archive"),
    ]:
        command = commands.add_parser(name, help=description)
        command.add_argument("source", type=Path)
        command.add_argument("output", type=Path, help="new file to create")
    compare = commands.add_parser("compare", help="compare sizes and file contents")
    compare.add_argument("first", type=Path)
    compare.add_argument("second", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.command == "compare":
            return _compare(args.first, args.second)
        transform = compress if args.command == "compress" else decompress
        result = transform(_read(args.source))
        with args.output.open("xb") as output:
            output.write(result)
    except FileExistsError:
        print(f"error: output already exists: {args.output}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0
