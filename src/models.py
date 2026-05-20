from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


JobType = Literal[
    "document",
    "document_chunk",
    "work_item",
    "work_item_comment",
    "agent_memory",
]


class EmbeddingJob(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="allow")

    embedding_job_id: str | None = Field(default=None, alias="embeddingJobId")
    project_id: str = Field(alias="projectId")
    job_type: JobType = Field(alias="jobType")
    target_id: str = Field(alias="targetId")
    status: str | None = None
    model: str
    dimensions: int = 1536
    content_hash: str | None = Field(default=None, alias="contentHash")
    object_name: str | None = Field(default=None, alias="objectName")
    attempts: int | None = None
    max_attempts: int | None = Field(default=None, alias="maxAttempts")
    error_message: str | None = Field(default=None, alias="errorMessage")


class TextChunk(BaseModel):
    chunk_index: int
    content: str
    content_hash: str
    heading_path: list[str] = Field(default_factory=list)
    token_count: int
    char_count: int


class AppendedChunk(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    chunk_id: str = Field(alias="chunkId")
    document_id: str = Field(alias="documentId")
    project_id: str = Field(alias="projectId")
    chunk_index: int = Field(alias="chunkIndex")
    content_hash: str = Field(alias="contentHash")


class InvocationResult(BaseModel):
    ok: bool
    action: str
    project_id: str | None = None
    embedding_job_id: str | None = None
    job_type: str | None = None
    target_id: str | None = None
    chunks_appended: int = 0
    embeddings_appended: int = 0
    error: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
