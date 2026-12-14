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
async def _fetch_page(
    session: aiohttp.ClientSession,
    semaphore: asyncio.Semaphore,
    url: str,
    params: dict[str, Any],
    page: int,
) -> dict[str, Any]:
    async with semaphore:
        async with session.get(url, params={**params, "page": page}) as response:
            if response.status in RETRYABLE_STATUSES:
                raise RetryableResponseError(
                    f"Retryable HTTP status {response.status} for page {page}"
                )
            response.raise_for_status()
            return await response.json()


async def fetch_all_pages(
    settings: AppSettings,
) -> tuple[list[Any], int]:
    base_url = str(settings.api_url).rstrip("/")
    url = f"{base_url}/{settings.endpoint.lstrip('/')}"
    params: dict[str, Any] = {
        "access_key": settings.api_key.get_secret_value(),
        "start_date": settings.start_date.isoformat(),
        "end_date": settings.end_date.isoformat(),
        "per_page": 100,
    }
    semaphore = asyncio.Semaphore(settings.max_concurrency)
    timeout = aiohttp.ClientTimeout(total=settings.request_timeout_seconds)
    connector = aiohttp.TCPConnector(limit=settings.max_concurrency)

    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        first_page, retries = await _fetch_page(session, semaphore, url, params, page=1)
        try:
            total_pages = first_page["total_pages"]
            records = first_page["items"]
        except (KeyError, TypeError) as exc:
            raise RuntimeError(
                "API response must contain 'total_pages' and 'items'"
            ) from exc

        if not isinstance(total_pages, int) or total_pages < 1:
            raise RuntimeError("API response 'total_pages' must be a positive integer")
        if not isinstance(records, list):
            raise RuntimeError("API response 'items' must be a list")

        tasks = [
            _fetch_page(session, semaphore, url, params, page)
            for page in range(2, total_pages + 1)
        ]
        later_pages = await asyncio.gather(*tasks)

    all_records = list(records)
    for body, page_retries in later_pages:
        try:
            page_items = body["items"]
        except (KeyError, TypeError) as exc:
            raise RuntimeError("API page response must contain 'items'") from exc
        if not isinstance(page_items, list):
            raise RuntimeError("API response 'items' must be a list")
        all_records.extend(page_items)
        retries += page_retries

    return all_records, retries
