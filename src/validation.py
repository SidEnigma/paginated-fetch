from typing import Any

from pydantic import ValidationError

from .models import ApiRecord, RejectedRecord


def validate_records(
    records: list[Any],
) -> tuple[list[ApiRecord], list[RejectedRecord]]:
    valid_records: list[ApiRecord] = []
    rejected_records: list[RejectedRecord] = []

    for record in records:
        try:
            valid_records.append(ApiRecord.model_validate(record))
        except ValidationError as exc:
            rejected_records.append(
                RejectedRecord(
                    record=record,
                    reason=exc.errors(include_url=False),
                )
            )

    return valid_records, rejected_records
