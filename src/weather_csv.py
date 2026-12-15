import csv
import os
import tempfile
from datetime import datetime
from typing import Any

from pydantic import ValidationError

from .models import RejectedRecord, WeatherObservation

WEATHER_FIELD_NAMES = (
    "date",
    "country",
    "region",
    "observation_time",
    "temperature",
    "weather_code",
    "sunrise",
    "sunset",
    "co",
    "pm2_5",
    "wind_speed",
    "pressure",
    "precip",
    "humidity",
    "cloudcover",
)


def _required_object(parent: dict[str, Any], key: str) -> dict[str, Any]:
    value = parent.get(key)
    if not isinstance(value, dict):
        raise KeyError(key)
    return value


def flatten_current_response(
    response: dict[str, Any],
) -> tuple[WeatherObservation | None, RejectedRecord | None]:
    if response.get("success") is False:
        error = response.get("error")
        reason = error if isinstance(error, dict) else {"message": str(error)}
        return None, RejectedRecord(
            record=response,
            reason=[{"type": "weatherstack_error", "reason": reason}],
        )

    try:
        location = _required_object(response, "location")
        current = _required_object(response, "current")
        astro = _required_object(current, "astro")
        air_quality = _required_object(current, "air_quality")

        localtime = location["localtime"]
        if not isinstance(localtime, str) or " " not in localtime:
            raise ValueError("location.localtime must include a date and time")
        observation_date = datetime.strptime(
            localtime.split(" ", 1)[0],
            "%Y-%m-%d",
        ).date().isoformat()

        observation = WeatherObservation.model_validate(
            {
                "date": observation_date,
                "country": location["country"],
                "region": location["region"],
                "observation_time": current["observation_time"],
                "temperature": current["temperature"],
                "weather_code": current["weather_code"],
                "sunrise": astro["sunrise"],
                "sunset": astro["sunset"],
                "co": air_quality["co"],
                "pm2_5": air_quality["pm2_5"],
                "wind_speed": current["wind_speed"],
                "pressure": current["pressure"],
                "precip": current["precip"],
                "humidity": current["humidity"],
                "cloudcover": current["cloudcover"],
            }
        )
        return observation, None
    except (KeyError, TypeError, ValueError, ValidationError) as exc:
        if isinstance(exc, ValidationError):
            reasons = exc.errors(include_url=False)
        else:
            reasons = [{"type": "missing_or_invalid_field", "field": str(exc)}]
        return None, RejectedRecord(record=response, reason=reasons)


def write_weather_csv(
    output_directory: str,
    observations: list[WeatherObservation],
) -> str:
    os.makedirs(output_directory, exist_ok=True)
    output_path = os.path.join(output_directory, "weather_observations.csv")

    existing_rows: list[dict[str, Any]] = []
    if os.path.exists(output_path):
        with open(output_path, newline="", encoding="utf-8") as existing_file:
            existing_rows = list(csv.DictReader(existing_file))

    directory = os.path.dirname(output_path) or "."
    file_descriptor, temporary_path = tempfile.mkstemp(
        prefix=".tmp-",
        dir=directory,
        text=True,
    )
    try:
        with os.fdopen(file_descriptor, "w", newline="", encoding="utf-8") as output_file:
            writer = csv.DictWriter(output_file, fieldnames=WEATHER_FIELD_NAMES)
            writer.writeheader()

            for row in existing_rows:
                writer.writerow(
                    {field: row.get(field, "") for field in WEATHER_FIELD_NAMES}
                )

            for observation in observations:
                writer.writerow(observation.model_dump())

        os.replace(temporary_path, output_path)
    finally:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)

    return output_path
