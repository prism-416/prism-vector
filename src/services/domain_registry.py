from __future__ import annotations

from typing import Protocol

from src.models.events import VectorizeRequest


class DomainAdapter(Protocol):
    key: str

    def transform(self, request: VectorizeRequest) -> VectorizeRequest:
        """Apply domain-specific normalization before vectorization."""


class DefaultDomainAdapter:
    key = "default"

    def transform(self, request: VectorizeRequest) -> VectorizeRequest:
        return request


class DomainRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, DomainAdapter] = {
            DefaultDomainAdapter.key: DefaultDomainAdapter()
        }

    def register(self, adapter: DomainAdapter) -> None:
        self._adapters[adapter.key] = adapter

    def resolve(self, key: str) -> DomainAdapter:
        return self._adapters.get(key, self._adapters[DefaultDomainAdapter.key])
