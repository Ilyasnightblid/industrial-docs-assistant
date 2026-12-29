"""Chunking along headings.

A section is the unit, so citations stay precise. A section longer than MAX_TOKENS is split
between paragraphs, with about 10 % overlap. A table is never split if it fits the model.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

MAX_TOKENS = 500
OVERLAP_TOKENS = 50
MODEL_LIMIT = 8000


@dataclass(frozen=True)
class Block:
    heading_path: str
    text: str
    page: int | None = None
    is_table: bool = False


@dataclass(frozen=True)
class Chunk:
    heading_path: str
    content: str
    page_start: int | None
    page_end: int | None
    token_count: int


def split_long(block: Block, count: Callable[[str], int]) -> list[Block]:
    """Split an oversized block between sentences, then between words as a last resort."""
    limit = MODEL_LIMIT if block.is_table else MAX_TOKENS
    if count(block.text) <= limit:
        return [block]
    units = block.text.split("\n") if block.is_table else re.split(r"(?<=[.!?])\s+", block.text)
    if len(units) == 1:
        units = block.text.split()
    parts, current = [], []
    for unit in units:
        if current and count(" ".join([*current, unit])) > MAX_TOKENS:
            parts.append(" ".join(current))
            current = []
        current.append(unit)
    parts.append(" ".join(current))
    return [Block(block.heading_path, p, block.page, block.is_table) for p in parts]


def chunk_blocks(blocks: list[Block], count: Callable[[str], int]) -> list[Chunk]:
    chunks: list[Chunk] = []
    current: list[Block] = []
    fresh = 0  # blocks of `current` that are not overlap from the previous chunk

    def emit() -> None:
        content = "\n".join(b.text for b in current)
        pages = [b.page for b in current if b.page is not None]
        chunks.append(
            Chunk(
                current[0].heading_path,
                content,
                min(pages) if pages else None,
                max(pages) if pages else None,
                count(content),
            )
        )

    for block in (part for b in blocks for part in split_long(b, count)):
        if current and block.heading_path != current[0].heading_path:
            if fresh:
                emit()
            current, fresh = [], 0
        elif current and count("\n".join(b.text for b in [*current, block])) > MAX_TOKENS:
            emit()
            tail = current[-1]
            current = [tail] if count(tail.text) <= OVERLAP_TOKENS else []
            fresh = 0
        current.append(block)
        fresh += 1
    if fresh:
        emit()
    return chunks
