from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any


_DOCUMENT_OBJECT_RE = re.compile(
    r"(?:^|/)projects/(?P<project_id>[^/]+)/documents/(?P<document_id>[^/]+)/"
)
_COMMENT_OBJECT_RE = re.compile(
    r"(?:^|/)work[_-]?items/(?P<item_id>[^/]+)/comments/(?P<comment_id>[^/]+)"
)


def parse_invocations(raw_payload: Any) -> list[dict[str, Any]]:
    payload = _decode(raw_payload)
    if isinstance(payload, list):
        return [_normalize(item) for item in payload]

    if isinstance(payload, dict) and isinstance(payload.get("messages"), list):
        return [_normalize(_decode(message.get("body", message))) for message in payload["messages"]]

    if isinstance(payload, dict) and isinstance(payload.get("Records"), list):
        return [_normalize(_decode(record.get("body", record))) for record in payload["Records"]]

    return [_normalize(payload)]


def _decode(value: Any) -> Any:
    if hasattr(value, "getvalue"):
        value = value.getvalue()
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return {}
        return json.loads(stripped)
    return value


def _normalize(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Event payload must be a JSON object")

    normalized = _camelize_keys(payload)

    body = normalized.get("body")
    if isinstance(body, (str, bytes, dict)):
        body_payload = _decode(body)
        if isinstance(body_payload, dict):
            normalized = {**normalized, **_camelize_keys(body_payload)}

    data = normalized.get("data")
    if isinstance(data, dict):
        normalized = {**normalized, **_camelize_keys(data)}
        additional = data.get("additionalDetails")
        if isinstance(additional, dict):
            normalized = {**normalized, **_camelize_keys(additional)}

    embedding_job = normalized.get("embeddingJob") or normalized.get("job")
    if isinstance(embedding_job, dict):
        normalized = {**normalized, **_camelize_keys(embedding_job)}

    if "resourceName" in normalized and "objectName" not in normalized:
        normalized["objectName"] = normalized["resourceName"]

    if "namespaceName" in normalized and "namespace" not in normalized:
        normalized["namespace"] = normalized["namespaceName"]

    _derive_ids_from_object_name(normalized)
    _derive_comment_ids_from_object_name(normalized)

    if normalized.get("jobType") == "document" and "documentId" not in normalized:
        normalized["documentId"] = normalized.get("targetId")

    return normalized


def _camelize_keys(payload: dict[str, Any]) -> dict[str, Any]:
    aliases = {
        "project_id": "projectId",
        "embedding_job_id": "embeddingJobId",
        "job_type": "jobType",
        "target_id": "targetId",
        "object_name": "objectName",
        "bucket_name": "bucketName",
        "namespace_name": "namespaceName",
        "document_id": "documentId",
        "item_id": "itemId",
        "work_item_id": "itemId",
        "comment_id": "commentId",
        "agent_memory_id": "memoryId",
        "memory_id": "memoryId",
        "job_types": "jobTypes",
    }
    result: dict[str, Any] = {}
    for key, value in payload.items():
        result[aliases.get(key, key)] = value
    return result


def _derive_ids_from_object_name(payload: dict[str, Any]) -> None:
    object_name = payload.get("objectName")
    if not isinstance(object_name, str):
        return
    match = _DOCUMENT_OBJECT_RE.search(object_name)
    if not match:
        return
    payload.setdefault("projectId", match.group("project_id"))
    payload.setdefault("documentId", match.group("document_id"))
    payload.setdefault("targetId", match.group("document_id"))
    payload.setdefault("jobType", "document")


def _derive_comment_ids_from_object_name(payload: dict[str, Any]) -> None:
    object_name = payload.get("objectName")
    if not isinstance(object_name, str):
        return
    match = _COMMENT_OBJECT_RE.search(object_name)
    if not match:
        return
    payload.setdefault("itemId", match.group("item_id"))
    payload.setdefault("commentId", match.group("comment_id"))


def first_string(payload: dict[str, Any], keys: Iterable[str]) -> str | None:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, str) and value:
            return value
    return None
