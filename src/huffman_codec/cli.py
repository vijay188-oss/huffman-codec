import argparse
import sys
from pathlib import Path

from .codec import compress, compression_stats, decompress


def _read(path: Path) -> bytes:
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise ValueError(f"file not found: {path}") from None
    if not data:
        raise ValueError(f"empty file: {path}")
    return data


def _quantity(value: int, unit: str) -> str:
    return f"{value} {unit}" if abs(value) == 1 else f"{value} {unit}s"


def _report(path: Path, data: bytes) -> None:
    stats = compression_stats(data)
    size = stats.original_bytes
    width = stats.fixed_width
    print(f"Original size: {_quantity(size, 'byte')} ({path})")
    print(f"Distinct bytes (k): {stats.symbols}")
    print(f"Fixed-length (8 bits/byte): {size * 8} bits")
    if width:
        print(f"Fixed-length (ceil(log2(k)) = {width}): {size * width} bits")
    else:
        print("Fixed-length (ceil(log2(k))): n/a (one symbol)")
    bits = _quantity(stats.payload_bits, "bit")
    packed = _quantity(stats.payload_bytes, "byte")
    print(f"Huffman payload: {bits} ({packed} packed)")
    print(f"Header overhead: {stats.header_bytes} bytes (including tree)")
    print(f"Archive size: {stats.archive_bytes} bytes")
    print(f"Net savings: {_quantity(stats.saved_bytes, 'byte')} ({stats.saved_bytes / size:.2%})")


def _compare(first: Path, second: Path | None) -> int:
    a = _read(first)
    b = _read(second) if second is not None else None
    _report(first, a)
    if b is None:
        return 0
    print(f"{second}: {_quantity(len(b), 'byte')} ({len(b) / len(a):.2%} of first)")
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
    compare = commands.add_parser("compare", help="report compression and optionally compare files")
    compare.add_argument("first", type=Path, help="original file to measure")
    compare.add_argument("second", type=Path, nargs="?", help="file to check for equality")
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
