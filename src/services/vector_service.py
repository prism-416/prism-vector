from __future__ import annotations

from src.chunkers.text_chunker import TextChunker
from src.embedders.gemini_embedder import GeminiEmbedder
from src.models.events import ChunkRecord, VectorizeRequest
from src.repositories.vector_repository import VectorRepository
from src.utils.config import settings


class VectorService:
    def __init__(self) -> None:
        self._chunker = TextChunker(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            max_chunks=settings.max_chunks,
        )
        self._embedder = GeminiEmbedder()
        self._repository = VectorRepository()

    def vectorize_and_upsert(self, conn, request: VectorizeRequest) -> int:
        chunks = self._chunker.chunk(request.document.text)
        embeddings = self._embedder.embed_texts(chunks)

        rows: list[ChunkRecord] = []
        for index, (chunk, vector) in enumerate(zip(chunks, embeddings, strict=True)):
            rows.append(
                ChunkRecord(
                    chunk_id=f"{request.document.document_id}:{index}",
                    document_id=request.document.document_id,
                    chunk_index=index,
                    content=chunk,
                    embedding=vector,
                    metadata={
                        "tenant_id": request.tenant_id,
                        "source": request.source,
                        **request.document.metadata,
                    },
                )
            )

        return self._repository.upsert_chunks(conn, rows)
