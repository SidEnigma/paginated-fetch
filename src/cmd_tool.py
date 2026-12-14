import aiohttp
import asyncio
import json
import os
import random
import time
from datetime import date
from typing import Any

from pydantic import BaseModel, ValidationError

from pydantic_validation import ApiRecord

API_KEY = os.getenv("API_KEY")
MAX_CONCURRENCY = 5
MAX_RETRY_DELAY = 60.0
CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".config")

class ApiConfig(BaseModel):
    api_url: str
    endpoint: str
    start_date: date
    end_date: date
    output_directory: str


def load_config() -> ApiConfig:
    try:
        with open(CONFIG_PATH, encoding="utf-8") as config_file:
            config_data = json.load(config_file)
    except OSError as exc:
        raise RuntimeError(f"Cannot read config file: {CONFIG_PATH}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Config file is not valid JSON: {CONFIG_PATH}") from exc

    return ApiConfig.model_validate(config_data)


async def fetch_page(
        session: aiohttp.ClientSession,
        sem: asyncio.Semaphore,
        url: str,
        params: dict[str, Any],
        page: int,
        retries: int = 3,
) -> tuple[dict[str, Any], int]:
    """ Fetch one page while holding a slot in the concurrency limiter."""
    retry_count = 0
    async with sem:
        for attempt in range(retries + 1):
            try:
                async with session.get(url, params={**params, "page": page}) as resp:
                    if resp.status in (429, 500, 502, 503, 504) and attempt < retries:
                        retry_count += 1
                        delay = random.uniform(0, min(MAX_RETRY_DELAY, 2 ** attempt))
                        await asyncio.sleep(delay)
                        continue
                    resp.raise_for_status()
                    return await resp.json(), retry_count
            except (aiohttp.ClientConnectionError, asyncio.TimeoutError):
                if attempt == retries:
                    raise
                retry_count += 1
                delay = random.uniform(0, min(MAX_RETRY_DELAY, 2 ** attempt))
                await asyncio.sleep(delay)
        raise RuntimeError("Unreachable")

async def fetch_all_pages(
        url: str,
        *,
        params: dict[str, Any] | None = None,
        max_concurrency: int = 10,
        timeout: float = 20.0
) -> tuple[list[Any], int]:
    """Fetch every page of a page-numbered API and return all items in page order."""

    params = dict(params or {})
    sem = aiohttp.Semaphore(max_concurrency)
    timeout_cfg = aiohttp.ClientTimeout(total=timeout)
    connector = aiohttp.TCPConnector(limit=max_concurrency)

    async with aiohttp.ClientSession(timeout=timeout_cfg, connector=connector) as session:
        first, retry_count = await fetch_page(session, sem, url, params, page=1)
        try:
            total_pages = first["total_pages"]
            items = first["items"]
        except (KeyError, TypeError) as exc:
            raise RuntimeError(
                "API response must contain 'total_pages' and 'items'"
            ) from exc

        if total_pages < 1:
            return items, retry_count

        tasks = [
            fetch_page(session, sem, url, params, page=p)
            for p in range(2, total_pages + 1)
        ]

        pages = await asyncio.gather(*tasks)

    items = list(items)
    for body, page_retries in pages:
        items.extend(body["items"])
        retry_count += page_retries

    return items, retry_count


def validate_records(
    records: list[Any],
    quarantine_path: str,
) -> list[ApiRecord]:
    """Validate API records and append rejected records with reasons as JSONL."""

    os.makedirs(os.path.dirname(quarantine_path) or ".", exist_ok=True)
    validated: list[ApiRecord] = []

    with open(quarantine_path, "a", encoding="utf-8") as quarantine_file:
        for record in records:
            try:
                validated.append(ApiRecord.model_validate(record))
            except ValidationError as exc:
                json.dump(
                    {
                        "record": record,
                        "reason": exc.errors(include_url=False),
                    },
                    quarantine_file,
                    default=str,
                )
                quarantine_file.write("\n")

    return validated


def write_records_by_date(
    records: list[ApiRecord],
    output_directory: str,
) -> None:
    """Write valid records to one JSONL file per created_at date."""

    records_by_date: dict[str, list[ApiRecord]] = {}
    for record in records:
        partition_date = record.created_at.date().isoformat()
        records_by_date.setdefault(partition_date, []).append(record)

    for partition_date, partition_records in records_by_date.items():
        output_path = os.path.join(output_directory, f"{partition_date}.jsonl")
        with open(output_path, "w", encoding="utf-8") as output_file:
            for record in partition_records:
                output_file.write(record.model_dump_json() + "\n")


def main() -> None:
    start_time = time.perf_counter()
    if not API_KEY:
        raise RuntimeError("API KEY not set. Add it to .env file")

    config = load_config()
    url = f"{config.api_url.rstrip('/')}/{config.endpoint.lstrip('/')}"
    data, retry_count = asyncio.run(
        fetch_all_pages(
            url,
            params={
                "start_date": config.start_date.isoformat(),
                "end_date": config.end_date.isoformat(),
                "per_page": 100,
            },
            max_concurrency=MAX_CONCURRENCY,
        )
    )
    os.makedirs(config.output_directory, exist_ok=True)
    quarantine_path = os.path.join(config.output_directory, "quarantine.jsonl")
    valid_records = validate_records(data, quarantine_path)
    write_records_by_date(valid_records, config.output_directory)

    summary = {
        "records_fetched": len(data),
        "records_valid": len(valid_records),
        "records_invalid": len(data) - len(valid_records),
        "retries": retry_count,
        "elapsed_seconds": time.perf_counter() - start_time,
    }
    summary_path = os.path.join(config.output_directory, "run_summary.json")
    with open(summary_path, "w", encoding="utf-8") as summary_file:
        json.dump(summary, summary_file, indent=2)
        summary_file.write("\n")

    print(f"Fetched {len(data)} records; validated {len(valid_records)}")
    print(f"Quarantined {len(data) - len(valid_records)} records to {quarantine_path}")
    print(f"Wrote valid records as date-partitioned JSONL in {config.output_directory}")
    print(f"Run summary written to {summary_path}")


if __name__ == "__main__":
    main()

        






    
