from .client import fetch_current
from .configuration import AppSettings
from .models import RunSummary
from .storage import write_quarantine, write_summary
from .cmd_run import run_commands_for_files
from .utilities import elapsed_timer
from .weather_csv import flatten_current_response, write_weather_csv


async def run_pipeline(settings: AppSettings) -> RunSummary:
    with elapsed_timer() as timer:
        response, retries = await fetch_current(settings)
        observation, rejected_record = flatten_current_response(response)

        valid_observations = [observation] if observation is not None else []
        rejected_records = [rejected_record] if rejected_record is not None else []

        csv_path = write_weather_csv(settings.output_directory, valid_observations)
        write_quarantine(settings.output_directory, rejected_records)
        subprocess_results = await run_commands_for_files(
            settings.external_command,
            [csv_path],
            settings.external_command_timeout_seconds,
        )

    summary = RunSummary(
        records_fetched=1,
        records_valid=len(valid_observations),
        records_invalid=len(rejected_records),
        retries=retries,
        elapsed_seconds=timer.elapsed_seconds,
        subprocess_results=subprocess_results,
    )
    write_summary(settings.output_directory, summary)
    return summary
