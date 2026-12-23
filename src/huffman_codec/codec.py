from collections import Counter
from collections.abc import Mapping
from heapq import heapify, heappop, heappush
from struct import Struct
from zlib import crc32

_MAGIC = b"HUF1"
_HEADER = Struct(">4sIBB")  # Magic, checksum, frequency width, symbol count minus one.
_Tree = int | tuple["_Tree", "_Tree"]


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


def _codes(root: _Tree) -> dict[int, tuple[int, int]]:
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


def compress(data: bytes) -> bytes:
    """Encode nonempty bytes as a self-contained Huffman archive."""
    if not data:
        raise ValueError("cannot compress empty input")
    counts = count_frequencies(data)
    codes = _codes(build_tree(counts))
    width = (max(counts.values()).bit_length() + 7) // 8
    out = bytearray(_HEADER.pack(_MAGIC, crc32(data), width, len(counts) - 1))
    for symbol, count in sorted(counts.items()):
        out.append(symbol)
        out.extend(count.to_bytes(width, "big"))

    bits = pending = 0
    for symbol in data:
        code, length = codes[symbol]
        bits = bits << length | code
        pending += length
        while pending >= 8:
            pending -= 8
            out.append(bits >> pending)
            bits &= (1 << pending) - 1
    if pending:
        out.append(bits << (8 - pending))
    return bytes(out)


def _decode(payload: memoryview, root: _Tree, size: int) -> bytes:
    if isinstance(root, int):
        if any(payload):
            raise ValueError("invalid single-symbol payload")
        return bytes([root]) * size

    out = bytearray()
    node = root
    for byte in payload:
        for shift in range(7, -1, -1):
            node = node[(byte >> shift) & 1]
            if isinstance(node, int):
                out.append(node)
                if len(out) == size:
                    return bytes(out)
                node = root
    raise ValueError("incomplete Huffman payload")


def decompress(archive: bytes) -> bytes:
    """Decode a Huffman archive, rejecting malformed or damaged data."""
    if not archive:
        raise ValueError("cannot decompress empty input")
    if len(archive) < _HEADER.size:
        raise ValueError("incomplete Huffman header")
    magic, checksum, width, last = _HEADER.unpack_from(archive)
    if magic != _MAGIC or not 1 <= width <= 8:
        raise ValueError("invalid Huffman header")

    start = _HEADER.size
    end = start + (last + 1) * (width + 1)
    if end > len(archive):
        raise ValueError("incomplete frequency table")
    counts = {}
    for pos in range(start, end, width + 1):
        symbol = archive[pos]
        count = int.from_bytes(archive[pos + 1 : pos + 1 + width], "big")
        if symbol in counts:
            raise ValueError("invalid frequency table")
        counts[symbol] = count

    root = build_tree(counts)
    codes = _codes(root)
    bit_count = sum(count * codes[s][1] for s, count in counts.items())
    payload = memoryview(archive)[end:]
    if len(payload) != (bit_count + 7) // 8:
        raise ValueError("incorrect Huffman payload length")
    if payload[-1] & ((1 << (-bit_count % 8)) - 1):
        raise ValueError("invalid Huffman padding")

    data = _decode(payload, root, sum(counts.values()))
    if crc32(data) != checksum or count_frequencies(data) != counts:
        raise ValueError("corrupt Huffman archive")
    return data
