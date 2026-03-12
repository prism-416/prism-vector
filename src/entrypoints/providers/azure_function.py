from __future__ import annotations

import json
from typing import Any

from src.entrypoints.handler import handle_payload


def main(req: Any) -> Any:
    try:
        body = req.get_json()
    except ValueError:
        body = req.get_body().decode("utf-8")

    response = handle_payload(body)

    # Import locally so azure-functions is optional for non-Azure deployments.
    import azure.functions as func

    return func.HttpResponse(
        body=json.dumps(response["body"]),
        status_code=response["status_code"],
        mimetype="application/json",
    )
