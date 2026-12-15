import asyncio
from typing import Any

import aiohttp

from .configuration import AppSettings
from .utilities import async_retry

RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
RETRY_COUNT = 3
MAX_RETRY_DELAY_SECONDS = 60.0


class RetryableResponseError(Exception):
    pass


@async_retry(
    retries=RETRY_COUNT,
    max_delay_seconds=MAX_RETRY_DELAY_SECONDS,
    retry_on=(
        aiohttp.ClientConnectionError,
        asyncio.TimeoutError,
        RetryableResponseError,
    ),
)
async def _fetch_current(
    session: aiohttp.ClientSession,
    semaphore: asyncio.Semaphore,
    url: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    async with semaphore:
        async with session.get(url, params=params) as response:
            if response.status in RETRYABLE_STATUSES:
                raise RetryableResponseError(
                    f"Retryable HTTP status {response.status}"
                )
            response.raise_for_status()
            body = await response.json()

    if not isinstance(body, dict):
        raise RuntimeError("API response must be a JSON object")
    if body.get("success") is False:
        error = body.get("error")
        if isinstance(error, dict):
            detail = error.get("info") or error.get("code") or "Provider request failed"
        else:
            detail = str(error) if error else "Provider request failed"
        raise RuntimeError(f"Weatherstack API error: {detail}")
    return body


async def fetch_current(settings: AppSettings) -> tuple[dict[str, Any], int]:
    base_url = str(settings.api_url).rstrip("/")
    url = f"{base_url}/{settings.endpoint.lstrip('/')}"
    params: dict[str, Any] = {
        "access_key": settings.api_key.get_secret_value(),
        **settings.request_params,
    }
    semaphore = asyncio.Semaphore(settings.max_concurrency)
    timeout = aiohttp.ClientTimeout(total=settings.request_timeout_seconds)
    connector = aiohttp.TCPConnector(limit=settings.max_concurrency)

    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        response, retries = await _fetch_current(session, semaphore, url, params)

    return response, retries
