from __future__ import annotations

import json
from typing import Any

from worker_handler import handle_event


def handler(ctx: Any, data: Any = None):
    raw_payload = "{}"
    if data is not None:
        raw_payload = data.getvalue().decode("utf-8")

    response_payload = handle_event(raw_payload)

    from fdk import response

    return response.Response(
        ctx,
        response_data=json.dumps(response_payload["body"]),
        headers={"Content-Type": "application/json"},
        status_code=response_payload["status_code"],
    )
