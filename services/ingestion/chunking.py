from __future__ import annotations

from .models import Chunk


def chunk_text(text: str, *, size_words: int, overlap_words: int) -> list[Chunk]:
    if size_words <= 0 or overlap_words < 0 or overlap_words >= size_words:
        raise ValueError("size_words must be positive and overlap_words smaller than size_words")
    words, chunks, step = text.split(), [], size_words - overlap_words
    for start in range(0, len(words), step):
        segment = words[start : start + size_words]
        if not segment:
            break
        chunks.append(Chunk(index=len(chunks), text=" ".join(segment)))
        if start + size_words >= len(words):
            break
    return chunks
