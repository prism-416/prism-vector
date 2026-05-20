from __future__ import annotations

import logging
from typing import Any

from pydantic import ValidationError

from api_client import PrismApiClient
from chunking import TextChunker
from config import settings
from embeddings import GeminiEmbeddingClient
from event_parser import first_string, parse_invocations
from hashing import sha256_text
from models import EmbeddingJob, InvocationResult, TextChunk
from storage import ObjectStorageClient


logger = logging.getLogger(__name__)


class VectorWorker:
    def __init__(
        self,
        *,
        api_client: Any | None = None,
        embedder: Any | None = None,
        storage: Any | None = None,
        chunker: TextChunker | None = None,
    ) -> None:
        self._api = api_client
        self._embedder = embedder
        self._storage = storage
        self._chunker = chunker or TextChunker(
            settings.chunk_size,
            settings.chunk_overlap,
            settings.max_chunks,
            settings.chunk_tokenizer_model,
        )

    def handle_event(self, raw_payload: Any) -> dict[str, Any]:
        payloads = parse_invocations(raw_payload)
        results = [self._handle_invocation(payload) for payload in payloads]
        return {
            "ok": all(result.ok for result in results),
            "results": [result.model_dump(exclude_none=True) for result in results],
        }

    def _handle_invocation(self, payload: dict[str, Any]) -> InvocationResult:
        if self._is_claim_invocation(payload):
            return self._claim_and_process(payload)

        try:
            job = self._job_from_payload(payload)
        except (KeyError, ValidationError, ValueError) as exc:
            return InvocationResult(ok=False, action="parse", error=str(exc))

        return self._process_job_with_status(job, payload)

    def _is_claim_invocation(self, payload: dict[str, Any]) -> bool:
        return payload.get("action") == "claim" or payload.get("claim") is True

    def _claim_and_process(self, payload: dict[str, Any]) -> InvocationResult:
        project_id = first_string(payload, ["projectId"]) or settings.claim_project_id
        if not project_id:
            return InvocationResult(
                ok=False,
                action="claim",
                error="projectId is required for claim mode",
            )

        job_types = payload.get("jobTypes") or settings.claim_job_type_list
        if isinstance(job_types, str):
            job_types = [item.strip() for item in job_types.split(",") if item.strip()]
        limit = int(payload.get("limit") or settings.claim_limit)
        model = first_string(payload, ["model"]) or settings.embedding_model

        try:
            jobs = self._api_client.claim_embedding_jobs(project_id, job_types, model, limit)
            child_results = [
                self._process_job_with_status(
                    job,
                    {**payload, **job.model_dump(by_alias=True, exclude_none=True)},
                )
                for job in jobs
            ]
            return InvocationResult(
                ok=all(result.ok for result in child_results),
                action="claim",
                project_id=project_id,
                details={
                    "claimed": len(jobs),
                    "results": [
                        result.model_dump(exclude_none=True) for result in child_results
                    ],
                },
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Claim invocation failed")
            return InvocationResult(
                ok=False,
                action="claim",
                project_id=project_id,
                error=str(exc),
            )

    def _process_job_with_status(
        self,
        job: EmbeddingJob,
        payload: dict[str, Any],
    ) -> InvocationResult:
        try:
            result = self._process_job(job, payload)
            if job.embedding_job_id:
                self._api_client.update_embedding_job(
                    job.project_id,
                    job.embedding_job_id,
                    "completed",
                )
            return result
        except Exception as exc:  # noqa: BLE001
            logger.exception("Embedding job failed")
            if job.embedding_job_id:
                try:
                    self._api_client.update_embedding_job(
                        job.project_id,
                        job.embedding_job_id,
                        "failed",
                        str(exc),
                    )
                except Exception:  # noqa: BLE001
                    logger.exception("Failed to update embedding job failure status")
            return InvocationResult(
                ok=False,
                action="process",
                project_id=job.project_id,
                embedding_job_id=job.embedding_job_id,
                job_type=job.job_type,
                target_id=job.target_id,
                error=str(exc),
            )

    def _process_job(
        self,
        job: EmbeddingJob,
        payload: dict[str, Any],
    ) -> InvocationResult:
        if job.job_type == "document":
            return self._process_document_job(job, payload)
        if job.job_type == "document_chunk":
            return self._process_document_chunk_job(job, payload)
        if job.job_type == "work_item":
            return self._process_work_item_job(job, payload)
        if job.job_type == "work_item_comment":
            return self._process_work_item_comment_job(job, payload)
        if job.job_type == "agent_memory":
            return self._process_agent_memory_job(job, payload)
        raise ValueError(f"Unsupported jobType: {job.job_type}")

    def _process_document_job(
        self,
        job: EmbeddingJob,
        payload: dict[str, Any],
    ) -> InvocationResult:
        document_id = first_string(payload, ["documentId"]) or job.target_id
        text = self._resolve_text(payload, job)
        chunks = self._chunker.chunk(text)
        if not chunks:
            raise ValueError("Document produced no chunks")

        appended_chunks = self._append_chunks(job.project_id, document_id, chunks)
        appended_by_index = {chunk.chunk_index: chunk for chunk in appended_chunks}
        vectors = self._embed_texts([chunk.content for chunk in chunks], job)

        embedding_payloads: list[dict[str, Any]] = []
        for chunk, vector in zip(chunks, vectors, strict=True):
            appended = appended_by_index[chunk.chunk_index]
            embedding_payloads.append(
                {
                    "chunkId": appended.chunk_id,
                    "contentHash": chunk.content_hash,
                    "model": job.model,
                    "dimensions": job.dimensions,
                    "embedding": vector,
                }
            )

        embeddings_appended = self._append_embedding_batches(
            job.project_id,
            document_id,
            embedding_payloads,
        )
        return InvocationResult(
            ok=True,
            action="process",
            project_id=job.project_id,
            embedding_job_id=job.embedding_job_id,
            job_type=job.job_type,
            target_id=document_id,
            chunks_appended=len(appended_chunks),
            embeddings_appended=embeddings_appended,
        )

    def _process_document_chunk_job(
        self,
        job: EmbeddingJob,
        payload: dict[str, Any],
    ) -> InvocationResult:
        document_id = first_string(payload, ["documentId"])
        if not document_id:
            raise ValueError("documentId is required for document_chunk jobs")
        content = self._resolve_text(payload, job)
        content_hash = job.content_hash or sha256_text(content)
        vector = self._embed_texts([content], job)[0]
        count = self._append_embedding_batches(
            job.project_id,
            document_id,
            [
                {
                    "chunkId": job.target_id,
                    "contentHash": content_hash,
                    "model": job.model,
                    "dimensions": job.dimensions,
                    "embedding": vector,
                }
            ],
        )
        return InvocationResult(
            ok=True,
            action="process",
            project_id=job.project_id,
            embedding_job_id=job.embedding_job_id,
            job_type=job.job_type,
            target_id=job.target_id,
            embeddings_appended=count,
        )

    def _process_work_item_job(
        self,
        job: EmbeddingJob,
        payload: dict[str, Any],
    ) -> InvocationResult:
        item_id = first_string(payload, ["itemId"]) or job.target_id
        work_item = self._api_client.get_work_item(job.project_id, item_id)
        title = str(work_item["title"])
        description = str(work_item["description"])
        embedded_description = f"{title}\n\n{description}".strip()
        content_hash = job.content_hash or sha256_text(embedded_description)
        vector = self._embed_texts([embedded_description], job)[0]
        self._api_client.upsert_work_item_embedding(
            job.project_id,
            item_id,
            {
                "embeddedTitle": title[:50],
                "embeddedDescription": embedded_description,
                "contentHash": content_hash,
                "model": job.model,
                "dimensions": job.dimensions,
                "embedding": vector,
            },
        )
        return InvocationResult(
            ok=True,
            action="process",
            project_id=job.project_id,
            embedding_job_id=job.embedding_job_id,
            job_type=job.job_type,
            target_id=item_id,
            embeddings_appended=1,
        )

    def _process_work_item_comment_job(
        self,
        job: EmbeddingJob,
        payload: dict[str, Any],
    ) -> InvocationResult:
        item_id = first_string(payload, ["itemId", "workItemId"])
        if not item_id:
            raise ValueError("itemId is required for work_item_comment jobs")
        comment_id = first_string(payload, ["commentId"]) or job.target_id
        body = first_string(payload, ["body", "content", "text"])
        if not body:
            body = self._fetch_comment_body(job.project_id, item_id, comment_id)
        content_hash = job.content_hash or sha256_text(body)
        vector = self._embed_texts([body], job)[0]
        self._api_client.upsert_work_item_comment_embedding(
            job.project_id,
            item_id,
            comment_id,
            {
                "embeddedBody": body[:2000],
                "contentHash": content_hash,
                "model": job.model,
                "dimensions": job.dimensions,
                "embedding": vector,
            },
        )
        return InvocationResult(
            ok=True,
            action="process",
            project_id=job.project_id,
            embedding_job_id=job.embedding_job_id,
            job_type=job.job_type,
            target_id=comment_id,
            embeddings_appended=1,
        )

    def _process_agent_memory_job(
        self,
        job: EmbeddingJob,
        payload: dict[str, Any],
    ) -> InvocationResult:
        memory_id = first_string(payload, ["memoryId"]) or job.target_id
        content = first_string(payload, ["content", "body", "text"])
        if not content:
            raise ValueError(
                "agent_memory jobs require inline content because the API exposes "
                "an upsert endpoint but no read endpoint for a single memory"
            )
        content_hash = job.content_hash or sha256_text(content)
        vector = self._embed_texts([content], job)[0]
        self._api_client.upsert_agent_memory_embedding(
            job.project_id,
            memory_id,
            {
                "contentHash": content_hash,
                "model": job.model,
                "dimensions": job.dimensions,
                "embedding": vector,
            },
        )
        return InvocationResult(
            ok=True,
            action="process",
            project_id=job.project_id,
            embedding_job_id=job.embedding_job_id,
            job_type=job.job_type,
            target_id=memory_id,
            embeddings_appended=1,
        )

    def _append_chunks(
        self,
        project_id: str,
        document_id: str,
        chunks: list[TextChunk],
    ):
        payloads = [
            {
                "chunkIndex": chunk.chunk_index,
                "headingPath": list(dict.fromkeys(chunk.heading_path)),
                "content": chunk.content,
                "contentHash": chunk.content_hash,
                "tokenCount": chunk.token_count,
                "charCount": chunk.char_count,
            }
            for chunk in chunks
        ]
        appended = []
        for start in range(0, len(payloads), 500):
            appended.extend(
                self._api_client.append_document_chunks(
                    project_id,
                    document_id,
                    payloads[start : start + 500],
                )
            )
        return appended

    def _append_embedding_batches(
        self,
        project_id: str,
        document_id: str,
        embeddings: list[dict[str, Any]],
    ) -> int:
        total = 0
        for start in range(0, len(embeddings), 100):
            total += self._api_client.append_document_chunk_embeddings(
                project_id,
                document_id,
                embeddings[start : start + 100],
            )
        return total

    def _resolve_text(self, payload: dict[str, Any], job: EmbeddingJob) -> str:
        inline = first_string(payload, ["text", "content", "documentText", "body"])
        if inline:
            return inline

        object_name = first_string(payload, ["objectName"]) or job.object_name
        if object_name:
            return self._object_storage.download_text(
                object_name,
                bucket_name=first_string(payload, ["bucketName"]),
                namespace=first_string(payload, ["namespace", "namespaceName"]),
            )

        raise ValueError("No inline text/content or objectName was provided")

    def _fetch_comment_body(self, project_id: str, item_id: str, comment_id: str) -> str:
        offset = 0
        limit = 100
        while True:
            page = self._api_client.list_work_item_comments(
                project_id,
                item_id,
                limit=limit,
                offset=offset,
            )
            for comment in page["comments"]:
                if comment["commentId"] == comment_id:
                    return str(comment["body"])
            offset += limit
            if offset >= int(page.get("total", 0)):
                break
        raise ValueError(f"Comment not found: {comment_id}")

    def _embed_texts(self, texts: list[str], job: EmbeddingJob) -> list[list[float]]:
        embedder = self._embedder
        if embedder is None:
            embedder = GeminiEmbeddingClient(model=job.model, dimensions=job.dimensions)
        elif isinstance(embedder, GeminiEmbeddingClient) and (
            embedder.model != job.model or embedder.dimensions != job.dimensions
        ):
            embedder = GeminiEmbeddingClient(model=job.model, dimensions=job.dimensions)
        return embedder.embed_texts(texts)

    def _job_from_payload(self, payload: dict[str, Any]) -> EmbeddingJob:
        job_type = first_string(payload, ["jobType"])
        if not job_type and first_string(payload, ["documentId"]):
            job_type = "document"
        if not job_type:
            raise ValueError("jobType is required")

        target_id = first_string(payload, ["targetId"])
        if not target_id:
            target_id = first_string(
                payload,
                ["documentId", "itemId", "commentId", "memoryId", "chunkId"],
            )
        if not target_id:
            raise ValueError("targetId is required")

        project_id = first_string(payload, ["projectId"])
        if not project_id:
            raise ValueError("projectId is required")

        return EmbeddingJob.model_validate(
            {
                **payload,
                "projectId": project_id,
                "jobType": job_type,
                "targetId": target_id,
                "model": first_string(payload, ["model"]) or settings.embedding_model,
                "dimensions": int(payload.get("dimensions") or settings.embedding_dimensions),
            }
        )

    @property
    def _api_client(self):
        if self._api is None:
            self._api = PrismApiClient()
        return self._api

    @property
    def _object_storage(self):
        if self._storage is None:
            self._storage = ObjectStorageClient()
        return self._storage
