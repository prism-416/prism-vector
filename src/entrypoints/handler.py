from __future__ import annotations

from typing import Any

from worker_handler import handle_event


def handle_payload(raw_payload: Any) -> dict[str, Any]:
    return handle_event(raw_payload)
