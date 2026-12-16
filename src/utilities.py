import asyncio
import random
import time
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import wraps
from typing import ParamSpec, TypeVar

P = ParamSpec("P")
T = TypeVar("T")


def async_retry(
    *,
    retries: int,
    max_delay_seconds: float,
    retry_on: tuple[type[BaseException], ...],
) -> Callable[
    [Callable[P, Awaitable[T]]],
    Callable[P, Awaitable[tuple[T, int]]],
]:
    def decorate(
        function: Callable[P, Awaitable[T]],
    ) -> Callable[P, Awaitable[tuple[T, int]]]:
        @wraps(function)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> tuple[T, int]:
            for attempt in range(retries + 1):
                try:
                    return await function(*args, **kwargs), attempt
                except retry_on as exc:
                    if attempt == retries:
                        raise
                    retry_after = getattr(exc, "retry_after", None)
                    if isinstance(retry_after, (int, float)):
                        delay = min(max_delay_seconds, max(0.0, float(retry_after)))
                    else:
                        delay = random.uniform(
                            0,
                            min(max_delay_seconds, 2**attempt),
                        )
                    await asyncio.sleep(delay)
            raise RuntimeError("Retry loop exited unexpectedly")

        return wrapper

    return decorate


@dataclass
class ElapsedTimer:
    elapsed_seconds: float = 0.0


@contextmanager
def elapsed_timer() -> Iterator[ElapsedTimer]:
    timer = ElapsedTimer()
    started_at = time.perf_counter()
    try:
        yield timer
    finally:
        timer.elapsed_seconds = time.perf_counter() - started_at
