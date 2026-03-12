from __future__ import annotations

from typing import Any

from src.entrypoints.handler import handle_payload


def handler(request: Any):
    body = request.get_json(silent=True)
    if body is None:
        body = request.data.decode("utf-8")
    response = handle_payload(body)
    return response["body"], response["status_code"]
