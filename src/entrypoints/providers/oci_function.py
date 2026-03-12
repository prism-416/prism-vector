from __future__ import annotations

import json
from typing import Any

from src.entrypoints.handler import handle_payload


def handler(ctx: Any, data: Any = None):
    raw_payload = "{}"
    if data is not None:
        # OCI FDK passes request body as a stream-like object.
        raw_payload = data.getvalue().decode("utf-8")

    response_payload = handle_payload(raw_payload)

    # Import locally so fdk is optional in non-OCI deployments.
    from fdk import response

    return response.Response(
        ctx,
        response_data=json.dumps(response_payload["body"]),
        headers={"Content-Type": "application/json"},
        status_code=response_payload["status_code"],
    )
