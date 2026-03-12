from __future__ import annotations

import json
from typing import Any

from src.entrypoints.handler import handle_payload


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    body = event.get("body", event)
    response = handle_payload(body)
    return {
        "statusCode": response["status_code"],
        "body": json.dumps(response["body"]),
    }
