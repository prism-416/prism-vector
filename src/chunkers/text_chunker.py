from __future__ import annotations


class TextChunker:
    def __init__(self, chunk_size: int, chunk_overlap: int, max_chunks: int) -> None:
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.max_chunks = max_chunks

    def chunk(self, text: str) -> list[str]:
        clean_text = " ".join(text.split())
        if not clean_text:
            return []

        chunks: list[str] = []
        start = 0
        step = self.chunk_size - self.chunk_overlap

        while start < len(clean_text) and len(chunks) < self.max_chunks:
            end = min(start + self.chunk_size, len(clean_text))
            chunks.append(clean_text[start:end].strip())
            start += step

        return [c for c in chunks if c]
