import json
import os
from datetime import date
from typing import Annotated, Any

from dotenv import load_dotenv
from pydantic import AnyHttpUrl, BaseModel, Field, SecretStr, model_validator

CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    ".config",
)


class AppSettings(BaseModel):
    api_url: AnyHttpUrl
    endpoint: str
    start_date: date
    end_date: date
    cities: list[str] = Field(default_factory=list)
    output_directory: str
    api_key: SecretStr
    request_params: dict[str, Any] = Field(default_factory=dict)
    max_concurrency: Annotated[int, Field(gt=0)] = 5
    request_timeout_seconds: Annotated[float, Field(gt=0)] = 20.0
    request_rate_limit_seconds: Annotated[float, Field(gt=0)] = 1.0
    external_command: list[str] | None = None
    external_command_timeout_seconds: Annotated[float, Field(gt=0)] = 30.0

    @model_validator(mode="after")
    def validate_settings(self) -> "AppSettings":
        if not self.cities:
            raise ValueError("cities cannot be empty")
        if any(not city.strip() for city in self.cities):
            raise ValueError("cities cannot contain empty names")
        if self.start_date > self.end_date:
            raise ValueError("start_date must be on or before end_date")
        if self.external_command is not None:
            if not self.external_command:
                raise ValueError("external_command cannot be empty")
            if not any("{file}" in arg for arg in self.external_command):
                raise ValueError("external_command must include a {file} argument")
        return self


def load_settings(config_path: str = CONFIG_PATH) -> AppSettings:
    try:
        with open(config_path, encoding="utf-8") as config_file:
            config_data = json.load(config_file)
    except OSError as exc:
        raise RuntimeError(f"Cannot read config file: {config_path}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Config file is not valid JSON: {config_path}") from exc

    if not isinstance(config_data, dict):
        raise RuntimeError("Config file must contain a JSON object")

    load_dotenv()
    api_key = os.getenv("API_KEY")
    if not api_key:
        raise RuntimeError("API_KEY environment variable is not set")
    config_data["api_key"] = api_key
    return AppSettings.model_validate(config_data)
