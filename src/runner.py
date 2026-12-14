from .client import fetch_all_pages
from .configuration import AppSettings
from .models import RunSummary
from .storage import write_outputs, write_summary
from .subprocess import run_commands_for_files
from .utilities import elapsed_timer
from .validation import validate_records


async def run_pipeline(settings: AppSettings) -> RunSummary:
    with elapsed_timer() as timer:
        records, retries = await fetch_all_pages(settings)
        valid_records, rejected_records = validate_records(records)
        output_paths = write_outputs(
            valid_records,
            rejected_records,
            settings.output_directory,
        )
        subprocess_results = await run_commands_for_files(
            settings.external_command,
            output_paths,
            settings.external_command_timeout_seconds,
        )

    summary = RunSummary(
        records_fetched=len(records),
        records_valid=len(valid_records),
        records_invalid=len(rejected_records),
        retries=retries,
        elapsed_seconds=timer.elapsed_seconds,
        subprocess_results=subprocess_results,
    )
    write_summary(settings.output_directory, summary)
    return summary
