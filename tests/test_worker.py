from __future__ import annotations

from typing import Any

from chunking import TextChunker
from models import AppendedChunk, EmbeddingJob
from worker import VectorWorker


class FakeApiClient:
    def __init__(self) -> None:
        self.appended_chunks: list[dict[str, Any]] = []
        self.appended_embeddings: list[dict[str, Any]] = []
        self.job_updates: list[dict[str, Any]] = []
        self.work_item_embeddings: list[dict[str, Any]] = []
        self.claimed_jobs: list[EmbeddingJob] = []

    def claim_embedding_jobs(
        self,
        project_id: str,
        job_types: list[str],
        model: str,
        limit: int,
    ) -> list[EmbeddingJob]:
        return self.claimed_jobs[:limit]

    def update_embedding_job(
        self,
        project_id: str,
        embedding_job_id: str,
        status: str,
        error_message: str | None = None,
        scheduled_at: str | None = None,
    ) -> EmbeddingJob:
        self.job_updates.append(
            {
                "projectId": project_id,
                "embeddingJobId": embedding_job_id,
                "status": status,
                "errorMessage": error_message,
            }
        )
        return EmbeddingJob.model_validate(
            {
                "projectId": project_id,
                "embeddingJobId": embedding_job_id,
                "jobType": "document",
                "targetId": "document-1",
                "model": "test-model",
                "dimensions": 3,
                "status": status,
            }
        )

    def append_document_chunks(
        self,
        project_id: str,
        document_id: str,
        chunks: list[dict[str, Any]],
    ) -> list[AppendedChunk]:
        self.appended_chunks.extend(chunks)
        return [
            AppendedChunk.model_validate(
                {
                    "chunkId": f"chunk-{chunk['chunkIndex']}",
                    "documentId": document_id,
                    "projectId": project_id,
                    "chunkIndex": chunk["chunkIndex"],
                    "contentHash": chunk["contentHash"],
                }
            )
            for chunk in chunks
        ]

    def append_document_chunk_embeddings(
        self,
        project_id: str,
        document_id: str,
        embeddings: list[dict[str, Any]],
    ) -> int:
        self.appended_embeddings.extend(embeddings)
        return len(embeddings)

    def get_work_item(self, project_id: str, item_id: str) -> dict[str, Any]:
        return {
            "itemId": item_id,
            "projectId": project_id,
            "title": "Fix parser",
            "description": "Handle OCI event payloads.",
        }

    def upsert_work_item_embedding(
        self,
        project_id: str,
        item_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        self.work_item_embeddings.append(payload)
        return payload


class FakeEmbedder:
    model = "test-model"
    dimensions = 3

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[float(index), 0.1, 0.2] for index, _ in enumerate(texts)]


class FakeStorage:
    def download_text(
        self,
        object_name: str,
        *,
        bucket_name: str | None = None,
        namespace: str | None = None,
    ) -> str:
        return f"# Stored\n\nContent from {bucket_name}/{object_name} in {namespace}."


def make_worker(api: FakeApiClient) -> VectorWorker:
    return VectorWorker(
        api_client=api,
        embedder=FakeEmbedder(),
        storage=FakeStorage(),
        chunker=TextChunker(chunk_size=200, chunk_overlap=20, max_chunks=10),
    )


def test_document_job_appends_chunks_embeddings_and_completes() -> None:
    api = FakeApiClient()
    worker = make_worker(api)

    result = worker.handle_event(
        {
            "projectId": "project-1",
            "embeddingJobId": "job-1",
            "jobType": "document",
            "targetId": "document-1",
            "model": "test-model",
            "dimensions": 3,
            "text": "# Intro\n\nThis is enough text to create a document chunk.",
        }
    )

    assert result["ok"] is True
    assert len(api.appended_chunks) == 1
    assert len(api.appended_embeddings) == 1
    assert api.appended_embeddings[0]["chunkId"] == "chunk-0"
    assert api.job_updates[-1]["status"] == "completed"


def test_document_job_can_read_text_from_object_storage() -> None:
    api = FakeApiClient()
    worker = make_worker(api)

    result = worker.handle_event(
        {
            "projectId": "project-1",
            "embeddingJobId": "job-1",
            "jobType": "document",
            "targetId": "document-1",
            "objectName": "projects/project-1/documents/document-1/source.md",
            "bucketName": "docs",
            "namespace": "tenantns",
            "model": "test-model",
            "dimensions": 3,
        }
    )

    assert result["ok"] is True
    assert api.appended_chunks[0]["content"].startswith("# Stored")
    assert api.job_updates[-1]["status"] == "completed"


def test_failed_job_is_marked_failed() -> None:
    api = FakeApiClient()
    worker = make_worker(api)

    result = worker.handle_event(
        {
            "projectId": "project-1",
            "embeddingJobId": "job-1",
            "jobType": "document",
            "targetId": "document-1",
            "model": "test-model",
            "dimensions": 3,
        }
    )

    assert result["ok"] is False
    assert api.job_updates[-1]["status"] == "failed"
    assert "No inline text/content or objectName" in api.job_updates[-1]["errorMessage"]


def test_work_item_job_fetches_item_and_upserts_embedding() -> None:
    api = FakeApiClient()
    worker = make_worker(api)

    result = worker.handle_event(
        {
            "projectId": "project-1",
            "embeddingJobId": "job-2",
            "jobType": "work_item",
            "targetId": "item-1",
            "model": "test-model",
            "dimensions": 3,
        }
    )

    assert result["ok"] is True
    assert api.work_item_embeddings[0]["embeddedTitle"] == "Fix parser"
    assert api.work_item_embeddings[0]["embedding"] == [0.0, 0.1, 0.2]
    assert api.job_updates[-1]["status"] == "completed"
