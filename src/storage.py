from collections.abc import Callable
import json
import os
import tempfile
from typing import TextIO

from .models import ApiRecord, RejectedRecord, RunSummary


def _write_atomically(path: str, write_content: Callable[[TextIO], None]) -> None:
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    file_descriptor, temporary_path = tempfile.mkstemp(
        prefix=".tmp-",
        dir=directory,
        text=True,
    )
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as output_file:
            write_content(output_file)
        os.replace(temporary_path, path)
    finally:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)


def write_outputs(
    valid_records: list[ApiRecord],
    rejected_records: list[RejectedRecord],
    output_directory: str,
) -> list[str]:
    os.makedirs(output_directory, exist_ok=True)
    records_by_date: dict[str, list[ApiRecord]] = {}
    for record in valid_records:
        partition_date = record.created_at.date().isoformat()
        records_by_date.setdefault(partition_date, []).append(record)

    output_paths: list[str] = []
    for partition_date, records in records_by_date.items():
        output_path = os.path.join(output_directory, f"{partition_date}.jsonl")

        def write_partition(output_file: TextIO) -> None:
            for record in records:
                output_file.write(record.model_dump_json() + "\n")

        _write_atomically(output_path, write_partition)
        output_paths.append(output_path)

    quarantine_path = os.path.join(output_directory, "quarantine.jsonl")

    def write_quarantine(output_file: TextIO) -> None:
        for rejected in rejected_records:
            output_file.write(
                rejected.model_dump_json(warnings="error") + "\n"
            )

    _write_atomically(quarantine_path, write_quarantine)
    return output_paths


def write_quarantine(
    output_directory: str,
    rejected_records: list[RejectedRecord],
) -> str:
    os.makedirs(output_directory, exist_ok=True)
    quarantine_path = os.path.join(output_directory, "quarantine.jsonl")

    def write_content(output_file: TextIO) -> None:
        for rejected in rejected_records:
            output_file.write(rejected.model_dump_json(warnings="error") + "\n")

    _write_atomically(quarantine_path, write_content)
    return quarantine_path


def write_summary(output_directory: str, summary: RunSummary) -> str:
    summary_path = os.path.join(output_directory, "run_summary.json")

    def write_content(output_file: TextIO) -> None:
        output_file.write(summary.model_dump_json(indent=2) + "\n")

    _write_atomically(summary_path, write_content)
    return summary_path
