from __future__ import annotations

from src.db.connection import get_connection
from src.models.events import VectorizeRequest
from src.services.domain_bootstrap import register_domain_adapters
from src.services.document_structurer import DocumentStructurer
from src.services.domain_registry import DomainRegistry
from src.services.vector_service import VectorService
from src.utils.config import settings


class VectorUpsertPipeline:
    def __init__(self) -> None:
        self._vector_service = VectorService()
        self._structurer = DocumentStructurer() if settings.enable_ai_structuring else None
        self._domains = DomainRegistry()
        register_domain_adapters(self._domains)

    async def run(self, request: VectorizeRequest) -> int:
        request = self._domains.resolve(request.domain).transform(request)

        if self._structurer:
            structured = await self._structurer.structure(
                request.document.text,
                request.document.metadata,
            )
            request.document.text = structured.cleaned_text
            request.document.metadata["summary"] = structured.summary
            request.document.metadata["tags"] = structured.tags

        with get_connection() as conn:
            return self._vector_service.vectorize_and_upsert(conn, request)
