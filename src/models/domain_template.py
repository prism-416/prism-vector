from __future__ import annotations

from src.models.events import VectorizeRequest
from src.services.domain_registry import DomainAdapter


class ExampleDomainAdapter(DomainAdapter):
    """
    Template adapter.
    Copy this class, rename key, and register in pipeline bootstrap.
    """

    key = "example-domain"

    def transform(self, request: VectorizeRequest) -> VectorizeRequest:
        request.document.metadata.setdefault("domain", self.key)
        return request
