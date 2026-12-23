from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from heapq import heapify, heappop, heappush
from struct import Struct
from zlib import crc32

from .bitio import BitReader, BitWriter

_MAGIC = b"HUF2"
_HEADER = Struct(">4sIBB")  # Magic, checksum, symbol count minus one, payload padding.
_Tree = int | tuple["_Tree", "_Tree"]
_Codes = dict[int, tuple[int, int]]


@dataclass(frozen=True)
class CompressionStats:
    original_bytes: int
    symbols: int
    payload_bits: int
    header_bytes: int

    @property
    def fixed_width(self) -> int:
        return (self.symbols - 1).bit_length()

    @property
    def payload_bytes(self) -> int:
        return (self.payload_bits + 7) // 8

    @property
    def archive_bytes(self) -> int:
        return self.header_bytes + self.payload_bytes

    @property
    def saved_bytes(self) -> int:
        return self.original_bytes - self.archive_bytes


def count_frequencies(data: bytes) -> Counter[int]:
    """Count occurrences of each byte value."""
    return Counter(data)


def build_tree(counts: Mapping[int, int]) -> _Tree:
    """Build a Huffman tree with byte leaves and (left, right) branches."""
    if not counts:
        raise ValueError("cannot build a tree from an empty frequency table")

    # Break ties by byte value, then by merge order, so table order cannot change the codes.
    heap: list[tuple[int, int, _Tree]] = []
    for symbol, count in counts.items():
        if not 0 <= symbol <= 255 or count <= 0:
            raise ValueError("expected byte values with positive frequencies")
        heap.append((count, symbol, symbol))
    heapify(heap)
    rank = 256
    while len(heap) > 1:
        a, _, left = heappop(heap)
        b, _, right = heappop(heap)
        heappush(heap, (a + b, rank, (left, right)))
        rank += 1
    return heap[0][2]


def _codes(root: _Tree) -> _Codes:
    if isinstance(root, int):
        # A lone leaf has no edges, so use one zero bit instead of an empty code.
        return {root: (0, 1)}
    codes = {}

    def visit(node: _Tree, bits: int, length: int) -> None:
        if isinstance(node, int):
            codes[node] = (bits, length)
            return
        visit(node[0], bits << 1, length + 1)
        visit(node[1], bits << 1 | 1, length + 1)

    visit(root, 0, 0)
    return codes


def _pack_tree(root: _Tree) -> bytes:
    writer = BitWriter()

    def visit(node: _Tree) -> None:
        if isinstance(node, int):
            writer.write(1)
            writer.write(node, 8)
        else:
            writer.write(0)
            visit(node[0])
            visit(node[1])

    visit(root)
    return writer.finish()


def _unpack_tree(reader: BitReader, symbols: int) -> _Tree:
    seen = set()

    def visit(depth: int) -> _Tree:
        # A full tree with k leaves has at most k - 1 branches on any path.
        if depth >= symbols:
            raise ValueError("invalid Huffman tree depth")
        if reader.read():
            symbol = reader.read(8)
            if symbol in seen:
                raise ValueError("duplicate byte in Huffman tree")
            seen.add(symbol)
            return symbol
        return visit(depth + 1), visit(depth + 1)

    root = visit(0)
    if reader.remaining or len(seen) != symbols:
        raise ValueError("incorrect Huffman tree size")
    return root


def _prepare(data: bytes) -> tuple[bytes, _Codes, int]:
    if not data:
        raise ValueError("cannot compress empty input")
    counts = count_frequencies(data)
    root = build_tree(counts)
    codes = _codes(root)
    bit_count = sum(count * codes[s][1] for s, count in counts.items())
    prefix = _HEADER.pack(_MAGIC, crc32(data), len(counts) - 1, -bit_count % 8)
    return prefix + _pack_tree(root), codes, bit_count


def compression_stats(data: bytes) -> CompressionStats:
    """Measure the archive without writing the payload."""
    header, codes, bit_count = _prepare(data)
    return CompressionStats(len(data), len(codes), bit_count, len(header))


def compress(data: bytes) -> bytes:
    """Encode nonempty bytes as a self-contained Huffman archive."""
    header, codes, _ = _prepare(data)
    writer = BitWriter()
    for symbol in data:
        writer.write(*codes[symbol])
    return header + writer.finish()


def _decode(payload: memoryview, root: _Tree, bit_count: int) -> bytes:
    if bit_count <= 0:
        raise ValueError("empty Huffman payload")
    reader = BitReader(payload, bit_count)
    if isinstance(root, int):
        if any(payload):
            raise ValueError("invalid single-symbol payload")
        return bytes([root]) * bit_count

    out = bytearray()
    while reader.remaining:
        node = root
        while isinstance(node, tuple):
            node = node[reader.read()]
        out.append(node)
    return bytes(out)


def _decode_v1(body: memoryview, width: int, symbols: int) -> bytes:
    """HUF1 stored byte frequencies in place of the tree."""
    if not 1 <= width <= 8:
        raise ValueError("invalid frequency width")
    end = symbols * (width + 1)
    if end > len(body):
        raise ValueError("incomplete frequency table")
    counts = {}
    for pos in range(0, end, width + 1):
        symbol = body[pos]
        count = int.from_bytes(body[pos + 1 : pos + 1 + width], "big")
        if symbol in counts:
            raise ValueError("invalid frequency table")
        counts[symbol] = count

    root = build_tree(counts)
    codes = _codes(root)
    bit_count = sum(count * codes[s][1] for s, count in counts.items())
    data = _decode(body[end:], root, bit_count)
    if count_frequencies(data) != counts:
        raise ValueError("incorrect byte frequencies")
    return data


def decompress(archive: bytes) -> bytes:
    """Decode a Huffman archive, rejecting malformed or damaged data."""
    if not archive:
        raise ValueError("cannot decompress empty input")
    if len(archive) < _HEADER.size:
        raise ValueError("incomplete Huffman header")
    magic, checksum, first, second = _HEADER.unpack_from(archive)
    body = memoryview(archive)[_HEADER.size:]
    if magic == b"HUF1":
        data = _decode_v1(body, first, second + 1)
    elif magic == _MAGIC:
        symbols, padding = first + 1, second
        if padding > 7:
            raise ValueError("invalid payload padding")
        # Each leaf costs nine bits and each of the k - 1 branches costs one.
        tree_bits = 10 * symbols - 1
        end = (tree_bits + 7) // 8
        root = _unpack_tree(BitReader(body[:end], tree_bits), symbols)
        payload = body[end:]
        data = _decode(payload, root, len(payload) * 8 - padding)
        if len(set(data)) != symbols:
            raise ValueError("unused symbol in Huffman tree")
    else:
        raise ValueError("invalid Huffman header")
    if crc32(data) != checksum:
        raise ValueError("corrupt Huffman archive")
    return data
