from __future__ import annotations

import logging
from typing import Any

from logging_config import configure_logging
from worker import VectorWorker


configure_logging()
logger = logging.getLogger(__name__)
worker = VectorWorker()


def handle_event(raw_payload: Any) -> dict[str, Any]:
    try:
        result = worker.handle_event(raw_payload)
        return {"status_code": 200 if result["ok"] else 500, "body": result}
    except ValueError as exc:
        return {"status_code": 400, "body": {"ok": False, "error": str(exc)}}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unhandled vector worker failure")
        return {"status_code": 500, "body": {"ok": False, "error": str(exc)}}
