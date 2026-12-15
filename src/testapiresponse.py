import json
import sys
from typing import Any
from dotenv import load_dotenv

import requests

from .configuration import load_settings

MAX_SHAPE_DEPTH = 4
MAX_OBJECT_FIELDS = 30


def describe_shape(value: Any, depth: int = 0) -> dict[str, Any]:
    if isinstance(value, dict):
        fields: dict[str, Any] = {}
        for key, child in list(value.items())[:MAX_OBJECT_FIELDS]:
            if depth >= MAX_SHAPE_DEPTH:
                fields[str(key)] = type(child).__name__
            else:
                fields[str(key)] = describe_shape(child, depth + 1)
        if len(value) > MAX_OBJECT_FIELDS:
            fields["..."] = f"{len(value) - MAX_OBJECT_FIELDS} more fields"
        return {"type": "object", "fields": fields}

    if isinstance(value, list):
        shape: dict[str, Any] = {"type": "array", "length": len(value)}
        if value:
            shape["item_0"] = (
                type(value[0]).__name__
                if depth >= MAX_SHAPE_DEPTH
                else describe_shape(value[0], depth + 1)
            )
        return shape

    return {"type": type(value).__name__}


def main() -> None:
    settings = load_settings()
    url = f"{str(settings.api_url).rstrip('/')}/{settings.endpoint.lstrip('/')}"
    params = {
        **settings.request_params,
        "access_key": settings.api_key.get_secret_value(),
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=settings.request_timeout_seconds,
        )
    except requests.RequestException as exc:
        print(f"Request failed ({type(exc).__name__}). Check network and endpoint.")
        raise SystemExit(1) from None

    print(f"HTTP status: {response.status_code}")
    print(f"Content-Type: {response.headers.get('Content-Type', 'not provided')}")
    request_id = response.headers.get("X-Request-ID")
    if request_id:
        print(f"Request ID: {request_id}")

    try:
        response_data = response.json()
    except requests.exceptions.JSONDecodeError:
        print("Response body is not valid JSON; body omitted.")
    else:
        print(f"JSON structure:\n{json.dumps(describe_shape(response_data), indent=2)}")

    if not response.ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
