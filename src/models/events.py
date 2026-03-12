from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class DocumentPayload(BaseModel):
    document_id: str = Field(..., description="Unique identifier of the source document")
    text: str = Field(..., min_length=1, description="Raw document text")
    metadata: dict[str, Any] = Field(default_factory=dict)


class VectorizeRequest(BaseModel):
    tenant_id: str = Field(..., description="Tenant/workspace key")
    domain: str = Field(default="default", description="Domain adapter key")
    source: str = Field(default="unknown", description="Source system name")
    document: DocumentPayload


class ChunkRecord(BaseModel):
    chunk_id: str
    document_id: str
    chunk_index: int
    content: str
    embedding: list[float]
    metadata: dict[str, Any] = Field(default_factory=dict)
