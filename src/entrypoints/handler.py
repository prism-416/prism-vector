from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from pydantic import ValidationError

from src.models.events import VectorizeRequest
from src.pipelines.vector_upsert_pipeline import VectorUpsertPipeline
from src.utils.logging import configure_logging


configure_logging()
logger = logging.getLogger(__name__)
pipeline = VectorUpsertPipeline()


def parse_payload(raw_payload: Any) -> dict[str, Any]:
    if isinstance(raw_payload, str):
        return json.loads(raw_payload)
    if isinstance(raw_payload, dict):
        return raw_payload
    raise ValueError("Payload must be dict or JSON string")


def handle_payload(raw_payload: Any) -> dict[str, Any]:
    try:
        payload = parse_payload(raw_payload)
        request = VectorizeRequest.model_validate(payload)
        upserted_count = asyncio.run(pipeline.run(request))
        return {
            "status_code": 200,
            "body": {
                "ok": True,
                "document_id": request.document.document_id,
                "upserted_count": upserted_count,
            },
        }
    except ValidationError as exc:
        return {"status_code": 400, "body": {"ok": False, "error": exc.errors()}}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Vectorization failed")
        return {"status_code": 500, "body": {"ok": False, "error": str(exc)}}
