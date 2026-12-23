"""Lossless Huffman compression for bytes."""

from .codec import (
    CompressionStats,
    build_tree,
    compress,
    compression_stats,
    count_frequencies,
    decompress,
)

__all__ = [
    "CompressionStats",
    "build_tree",
    "compress",
    "compression_stats",
    "count_frequencies",
    "decompress",
]
