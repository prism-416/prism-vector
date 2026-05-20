from __future__ import annotations

from semantic_text_splitter import MarkdownSplitter
import tiktoken

from hashing import sha256_text
from models import TextChunk


class TextChunker:
    def __init__(
        self,
        chunk_size: int,
        chunk_overlap: int,
        max_chunks: int,
        tokenizer_model: str = "cl100k_base",
    ) -> None:
        if chunk_size < 100:
            raise ValueError("chunk_size must be at least 100 tokens")
        if chunk_overlap < 0:
            raise ValueError("chunk_overlap must be non-negative")
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        if max_chunks < 1:
            raise ValueError("max_chunks must be positive")

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.max_chunks = max_chunks
        self._encoding = self._encoding_for_model(tokenizer_model)
        self._splitter = MarkdownSplitter.from_callback(
            self._token_count,
            chunk_size,
            overlap=chunk_overlap,
            trim=True,
        )

    def chunk(self, text: str) -> list[TextChunk]:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
        if not normalized:
            return []

        chunks: list[TextChunk] = []
        for content in self._splitter.chunks(normalized)[: self.max_chunks]:
            content = content.strip()
            if not content:
                continue
            chunks.append(
                TextChunk(
                    chunk_index=len(chunks),
                    content=content,
                    content_hash=sha256_text(content),
                    heading_path=[],
                    token_count=self._token_count(content),
                    char_count=len(content),
                )
            )
        return chunks

    def _token_count(self, value: str) -> int:
        return len(self._encoding.encode(value))

    def _encoding_for_model(self, model: str):
        try:
            return tiktoken.encoding_for_model(model)
        except KeyError:
            return tiktoken.get_encoding("cl100k_base")
