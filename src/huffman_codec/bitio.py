"""Buffered, most-significant-bit-first I/O."""


class BitWriter:
    def __init__(self) -> None:
        self._data = bytearray()
        self._buffer = 0
        self._pending = 0

    def write(self, value: int, width: int = 1) -> None:
        if width < 1 or value < 0 or value.bit_length() > width:
            raise ValueError("value does not fit the bit width")
        self._buffer = self._buffer << width | value
        self._pending += width
        while self._pending >= 8:
            self._pending -= 8
            self._data.append(self._buffer >> self._pending)
            self._buffer &= (1 << self._pending) - 1

    def finish(self) -> bytes:
        """Flush the last byte with zero padding on the right."""
        if self._pending:
            self.write(0, 8 - self._pending)
        return bytes(self._data)


class BitReader:
    def __init__(self, data: bytes | memoryview, bit_count: int | None = None) -> None:
        if bit_count is None:
            bit_count = len(data) * 8
        if bit_count < 0 or (bit_count + 7) // 8 != len(data):
            raise ValueError("incorrect bit stream length")
        padding = -bit_count % 8
        if padding and data[-1] & ((1 << padding) - 1):
            raise ValueError("nonzero padding bits")
        self.remaining = bit_count
        self._data = iter(data)
        self._buffer = 0
        self._pending = 0

    def read(self, width: int = 1) -> int:
        if width < 1:
            raise ValueError("bit width must be positive")
        if width > self.remaining:
            raise ValueError("unexpected end of bit stream")
        while self._pending < width:
            self._buffer = self._buffer << 8 | next(self._data)
            self._pending += 8
        self.remaining -= width
        self._pending -= width
        value = self._buffer >> self._pending
        self._buffer &= (1 << self._pending) - 1
        return value
