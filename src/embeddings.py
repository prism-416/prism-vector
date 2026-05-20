from __future__ import annotations

from typing import Any

import httpx
from pydantic_ai import Embedder
from pydantic_ai.embeddings.google import GoogleEmbeddingModel, GoogleEmbeddingSettings
from pydantic_ai.providers.google import GoogleProvider

from config import settings


class EmbeddingError(RuntimeError):
    pass


class GeminiEmbeddingClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        dimensions: int | None = None,
        batch_size: int | None = None,
        include_dimensions: bool | None = None,
    ) -> None:
        self.model = model or settings.embedding_model
        self.dimensions = dimensions or settings.embedding_dimensions
        self._api_key = api_key or settings.resolved_embedding_api_key
        self._base_url = base_url if base_url is not None else settings.gemini_api_base_url
        self._batch_size = min(batch_size or settings.embedding_batch_size, 100)
        self._include_dimensions = (
            settings.embedding_include_dimensions
            if include_dimensions is None
            else include_dimensions
        )
        provider = GoogleProvider(
            api_key=self._api_key,
            base_url=self._base_url,
            http_client=httpx.AsyncClient(timeout=settings.embedding_timeout_seconds),
        )
        model = GoogleEmbeddingModel(self.model, provider=provider)
        embedding_settings: GoogleEmbeddingSettings | None = None
        if self._include_dimensions:
            embedding_settings = GoogleEmbeddingSettings(
                dimensions=self.dimensions,
                google_task_type="RETRIEVAL_DOCUMENT",
            )
        self._embedder = Embedder(model, settings=embedding_settings)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            vectors.extend(self._embed_batch(batch))
        return vectors

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        try:
            response = self._embedder.embed_documents_sync(texts)
        except Exception as exc:  # noqa: BLE001
            raise EmbeddingError(f"Embedding request failed: {exc}") from exc

        vectors = [list(vector) for vector in response.embeddings]
        self._validate_vectors(vectors)
        return vectors

    def _validate_vectors(self, vectors: list[list[float]]) -> None:
        for vector in vectors:
            if len(vector) != self.dimensions:
                raise EmbeddingError(
                    f"Expected {self.dimensions} embedding dimensions, got {len(vector)}"
                )
