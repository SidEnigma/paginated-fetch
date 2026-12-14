from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ApiRecord(BaseModel):
    id: int
    name: str
    created_at: datetime
    score: float | None = None

    @field_validator("created_at")
    @classmethod
    def validate_created_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        if value > datetime.now(timezone.utc):
            raise ValueError("created_at cannot be in the future")
        return value


class RejectedRecord(BaseModel):
    record: Any
    reason: list[dict[str, Any]]


class CommandResult(BaseModel):
    file_path: str
    exit_code: int | None
    timed_out: bool


class RunSummary(BaseModel):
    records_fetched: int
    records_valid: int
    records_invalid: int
    retries: int
    elapsed_seconds: float
    subprocess_results: list[CommandResult] = Field(default_factory=list)
