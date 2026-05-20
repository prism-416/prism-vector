from __future__ import annotations

import time
from typing import Any

import httpx

from config import settings
from models import AppendedChunk, EmbeddingJob


class PrismApiError(RuntimeError):
    def __init__(self, method: str, path: str, status_code: int, body: str) -> None:
        self.method = method
        self.path = path
        self.status_code = status_code
        self.body = body
        super().__init__(f"{method} {path} failed with {status_code}: {body[:500]}")


class PrismApiClient:
    def __init__(
        self,
        base_url: str | None = None,
        token: str | None = None,
        timeout_seconds: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        self._base_url = (base_url or settings.prism_api_base_url).rstrip("/")
        self._token = token if token is not None else settings.prism_api_token
        if not self._token:
            raise RuntimeError("Set PRISM_API_TOKEN")
        self._timeout_seconds = timeout_seconds or settings.prism_api_timeout_seconds
        self._max_retries = (
            settings.prism_api_max_retries if max_retries is None else max_retries
        )

    def claim_embedding_jobs(
        self,
        project_id: str,
        job_types: list[str],
        model: str,
        limit: int,
    ) -> list[EmbeddingJob]:
        data = self._request(
            "POST",
            f"/projects/{project_id}/embedding-jobs/claim",
            json={"jobTypes": job_types, "model": model, "limit": limit},
        )
        return [EmbeddingJob.model_validate(item) for item in data["items"]]

    def update_embedding_job(
        self,
        project_id: str,
        embedding_job_id: str,
        status: str,
        error_message: str | None = None,
        scheduled_at: str | None = None,
    ) -> EmbeddingJob:
        payload: dict[str, Any] = {"status": status}
        if error_message:
            payload["errorMessage"] = error_message[:2000]
        if scheduled_at:
            payload["scheduledAt"] = scheduled_at
        data = self._request(
            "PATCH",
            f"/projects/{project_id}/embedding-jobs/{embedding_job_id}",
            json=payload,
        )
        return EmbeddingJob.model_validate(data)

    def append_document_chunks(
        self,
        project_id: str,
        document_id: str,
        chunks: list[dict[str, Any]],
    ) -> list[AppendedChunk]:
        data = self._request(
            "POST",
            f"/projects/{project_id}/documents/{document_id}/chunks",
            json={"chunks": chunks},
        )
        return [AppendedChunk.model_validate(item) for item in data["items"]]

    def append_document_chunk_embeddings(
        self,
        project_id: str,
        document_id: str,
        embeddings: list[dict[str, Any]],
    ) -> int:
        data = self._request(
            "POST",
            f"/projects/{project_id}/documents/{document_id}/chunks/embeddings",
            json={"embeddings": embeddings},
        )
        return int(data["count"])

    def get_work_item(self, project_id: str, item_id: str) -> dict[str, Any]:
        return self._request("GET", f"/projects/{project_id}/work-items/{item_id}")

    def upsert_work_item_embedding(
        self,
        project_id: str,
        item_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return self._request(
            "PUT",
            f"/projects/{project_id}/work-items/{item_id}/embedding",
            json=payload,
        )

    def list_work_item_comments(
        self,
        project_id: str,
        item_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> dict[str, Any]:
        return self._request(
            "GET",
            f"/projects/{project_id}/work-items/{item_id}/comments",
            params={"limit": limit, "offset": offset},
        )

    def upsert_work_item_comment_embedding(
        self,
        project_id: str,
        item_id: str,
        comment_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return self._request(
            "PUT",
            f"/projects/{project_id}/work-items/{item_id}/comments/{comment_id}/embedding",
            json=payload,
        )

    def upsert_agent_memory_embedding(
        self,
        project_id: str,
        memory_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return self._request(
            "PUT",
            f"/projects/{project_id}/agent-memories/{memory_id}/embedding",
            json=payload,
        )

    def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
        }
        if json is not None:
            headers["Content-Type"] = "application/json"

        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                with httpx.Client(timeout=self._timeout_seconds) as client:
                    response = client.request(
                        method,
                        f"{self._base_url}{path}",
                        headers=headers,
                        json=json,
                        params=params,
                    )
                if response.status_code >= 500 and attempt < self._max_retries:
                    time.sleep(0.2 * (attempt + 1))
                    continue
                if response.status_code >= 400:
                    raise PrismApiError(method, path, response.status_code, response.text)
                if response.status_code == 204 or not response.content:
                    return {}
                body = response.json()
                return body.get("data", body)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                if attempt >= self._max_retries:
                    break
                time.sleep(0.2 * (attempt + 1))
        raise RuntimeError(f"{method} {path} failed: {last_error}") from last_error
