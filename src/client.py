import asyncio
import time
from typing import Any

import aiohttp

from .configuration import AppSettings
from .utilities import async_retry

RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
RETRY_COUNT = 1
MAX_RETRY_DELAY_SECONDS = 60.0


class RetryableResponseError(Exception):
    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after

class RateLimiter:
    def __init__(self, interval_seconds: float) -> None:
        self.interval_seconds = interval_seconds
        self._lock = asyncio.Lock()
        self._last_request: float | None = None

    async def wait(self) -> None:
        async with self._lock:
            now = time.monotonic()
            if self._last_request is not None:
                elapsed = now - self._last_request
                if elapsed < self.interval_seconds:
                    await asyncio.sleep(self.interval_seconds - elapsed)
            self._last_request = time.monotonic()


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
    rate_limiter: RateLimiter,
) -> dict[str, Any]:
    await rate_limiter.wait()
    async with semaphore:
        async with session.get(url, params=params) as response:
            if response.status in RETRYABLE_STATUSES:
                retry_after_header = response.headers.get("Retry-After")
                retry_after = None
                if retry_after_header:
                    try:
                        retry_after = float(retry_after_header)
                    except ValueError:
                        retry_after = None
                raise RetryableResponseError(
                    f"Retryable HTTP status {response.status}",
                    retry_after=retry_after,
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


async def fetch_current(settings: AppSettings) -> tuple[list[dict[str, Any]], int]:
    base_url = str(settings.api_url).rstrip("/")
    url = f"{base_url}/{settings.endpoint.lstrip('/')}"
    semaphore = asyncio.Semaphore(settings.max_concurrency)
    timeout = aiohttp.ClientTimeout(total=settings.request_timeout_seconds)
    rate_limiter = RateLimiter(settings.request_rate_limit_seconds)
    connector = aiohttp.TCPConnector(limit=settings.max_concurrency)

    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        tasks = []
        for city in settings.cities:
            params: dict[str, Any] = {
                "access_key": settings.api_key.get_secret_value(),
                **settings.request_params,
                "query": city,
            }
            tasks.append(
                _fetch_current(session, semaphore, url, params, rate_limiter)
            )

        results = await asyncio.gather(*tasks, return_exceptions=True)

    responses: list[dict[str, Any]] = []
    retries = 0
    for city, result in zip(settings.cities, results):
        if isinstance(result, BaseException):
            responses.append(
                {
                    "success": False,
                    "error": {
                        "type": type(result).__name__,
                        "info": f"Request failed for {city}: {result}",
                    },
                }
            )
            if isinstance(result, RetryableResponseError):
                retries += RETRY_COUNT
            continue

        response, retry_count = result
        responses.append(response)
        retries += retry_count
    return responses, retries
